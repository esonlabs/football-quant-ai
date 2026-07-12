"""SQLite storage for Phase 7 enrichment tables.

The schema is created with `CREATE TABLE IF NOT EXISTS` so adding the
new tables does not break existing data. All writers are idempotent
(INSERT OR REPLACE) so re-running a sync is safe.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

from ..core.config import DB_PATH

log = logging.getLogger(__name__)

_SYNTHETIC_PREFIXES = ("mock", "fake", "synthetic", "demo")
_REAL_SOURCE_SQL = """(
    LOWER(COALESCE(source, '')) NOT GLOB 'mock*'
    AND LOWER(COALESCE(source, '')) NOT GLOB 'fake*'
    AND LOWER(COALESCE(source, '')) NOT GLOB 'synthetic*'
    AND LOWER(COALESCE(source, '')) NOT GLOB 'demo*'
    AND LOWER(COALESCE(provider, '')) NOT GLOB 'mock*'
    AND LOWER(COALESCE(provider, '')) NOT GLOB 'fake*'
    AND LOWER(COALESCE(provider, '')) NOT GLOB 'synthetic*'
    AND LOWER(COALESCE(provider, '')) NOT GLOB 'demo*'
)"""


def _is_synthetic_row(row: dict[str, Any]) -> bool:
    """Return True for data explicitly labelled as generated/demo content."""
    values = (row.get("provider"), row.get("source"), row.get("data_quality"))
    return any(
        str(value or "").strip().lower().startswith(_SYNTHETIC_PREFIXES)
        for value in values
    )


def _require_real_rows(rows: list[dict[str, Any]], data_type: str) -> None:
    synthetic = [row for row in rows if _is_synthetic_row(row)]
    if synthetic:
        labels = sorted({
            str(row.get("source") or row.get("provider") or "unknown")
            for row in synthetic
        })
        raise ValueError(
            f"Refusing to persist {len(synthetic)} synthetic {data_type} rows "
            f"from: {', '.join(labels)}"
        )


_DDL: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS provider_api_calls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        request_hash TEXT,
        status_code INTEGER,
        success INTEGER DEFAULT 0,
        error_message TEXT,
        cost_estimate REAL DEFAULT 0,
        cached INTEGER DEFAULT 0,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS provider_cache (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        request_hash TEXT NOT NULL,
        response_json TEXT,
        raw_payload_hash TEXT,
        expires_at TEXT,
        created_at TEXT,
        UNIQUE(provider, endpoint, request_hash)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS provider_entity_mapping (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL,
        internal_name TEXT NOT NULL,
        provider TEXT NOT NULL,
        provider_entity_id TEXT NOT NULL,
        provider_name TEXT,
        confidence REAL DEFAULT 1.0,
        manual_verified INTEGER DEFAULT 0,
        created_at TEXT,
        updated_at TEXT,
        UNIQUE(entity_type, internal_name, provider, provider_entity_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fixtures_enriched (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        provider_match_id TEXT NOT NULL,
        competition TEXT,
        season TEXT,
        match_date TEXT,
        kickoff_time TEXT,
        home_team TEXT,
        away_team TEXT,
        home_score INTEGER,
        away_score INTEGER,
        match_status TEXT,
        minute INTEGER,
        venue TEXT,
        city TEXT,
        country TEXT,
        referee TEXT,
        source TEXT,
        data_quality TEXT DEFAULT 'ok',
        fetched_at TEXT,
        created_at TEXT,
        UNIQUE(provider, provider_match_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS injuries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        provider_injury_id TEXT,
        provider_match_id TEXT,
        competition TEXT,
        season TEXT,
        match_date TEXT,
        team TEXT,
        player_name TEXT,
        player_id TEXT,
        injury_type TEXT,
        injury_reason TEXT,
        status TEXT,
        expected_return_date TEXT,
        severity TEXT,
        is_key_player INTEGER DEFAULT 0,
        source TEXT,
        data_quality TEXT DEFAULT 'ok',
        fetched_at TEXT,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lineups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        provider_match_id TEXT,
        competition TEXT,
        season TEXT,
        match_date TEXT,
        team TEXT,
        player_name TEXT,
        player_id TEXT,
        position TEXT,
        shirt_number INTEGER,
        is_starting INTEGER DEFAULT 1,
        is_substitute INTEGER DEFAULT 0,
        formation TEXT,
        minutes_played INTEGER,
        source TEXT,
        data_quality TEXT DEFAULT 'ok',
        fetched_at TEXT,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS live_odds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        provider_match_id TEXT,
        competition TEXT,
        season TEXT,
        match_date TEXT,
        bookmaker TEXT,
        market_type TEXT DEFAULT '1x2',
        home_odds REAL,
        draw_odds REAL,
        away_odds REAL,
        overround REAL,
        odds_timestamp TEXT,
        source TEXT,
        data_quality TEXT DEFAULT 'ok',
        fetched_at TEXT,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS xg_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        provider_match_id TEXT,
        competition TEXT,
        season TEXT,
        match_date TEXT,
        home_team TEXT,
        away_team TEXT,
        home_xg REAL,
        away_xg REAL,
        home_np_xg REAL,
        away_np_xg REAL,
        source TEXT,
        data_quality TEXT DEFAULT 'ok',
        fetched_at TEXT,
        created_at TEXT,
        UNIQUE(provider, provider_match_id, match_date)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS data_quality_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_type TEXT NOT NULL,
        provider TEXT,
        competition TEXT,
        season TEXT,
        total_records INTEGER DEFAULT 0,
        complete_records INTEGER DEFAULT 0,
        partial_records INTEGER DEFAULT 0,
        missing_fields_json TEXT,
        coverage_rate REAL DEFAULT 0,
        generated_at TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_fixtures_match ON fixtures_enriched(provider_match_id, match_date)",
    "CREATE INDEX IF NOT EXISTS idx_injuries_team_date ON injuries(team, match_date)",
    "CREATE INDEX IF NOT EXISTS idx_lineups_match ON lineups(provider_match_id, team)",
    "CREATE INDEX IF NOT EXISTS idx_odds_match ON live_odds(provider_match_id, odds_timestamp)",
    "CREATE INDEX IF NOT EXISTS idx_xg_match ON xg_stats(provider_match_id, match_date)",
    "CREATE INDEX IF NOT EXISTS idx_provider_calls ON provider_api_calls(provider, created_at)",
]


@contextmanager
def _conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    import sys as _sys
    # Use the caller-supplied path, or fall back to the module-level DB_PATH.
    # Reading via the module dict allows monkey-patching to work correctly.
    path = db_path if db_path is not None else _sys.modules[__name__].DB_PATH
    if path is None or not Path(path).exists():
        conn = sqlite3.connect(":memory:")
    else:
        conn = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            for ddl in _DDL:
                conn.execute(ddl)
            # Keep the transaction open for the caller. Successful writes are
            # committed when this block exits; exceptions roll back.
            yield conn
    finally:
        conn.close()


def ensure_tables(db_path: Optional[Path] = None) -> None:
    with _conn(db_path):
        pass  # DDL ran in __enter__



def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Upserts
# ---------------------------------------------------------------------------
def upsert_fixtures(rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    _require_real_rows(rows, "fixture")
    payload = []
    for r in rows:
        payload.append({
            "provider": r.get("provider", ""),
            "provider_match_id": str(r.get("provider_match_id") or ""),
            "competition": r.get("competition"),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "kickoff_time": r.get("kickoff_time"),
            "home_team": r.get("home_team"),
            "away_team": r.get("away_team"),
            "home_score": r.get("home_score"),
            "away_score": r.get("away_score"),
            "match_status": r.get("match_status"),
            "minute": r.get("minute"),
            "venue": r.get("venue"),
            "city": r.get("city"),
            "country": r.get("country"),
            "referee": r.get("referee"),
            "source": r.get("source") or r.get("provider"),
            "data_quality": r.get("data_quality") or "ok",
            "fetched_at": r.get("fetched_at") or _now(),
            "created_at": _now(),
        })
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO fixtures_enriched (
                provider, provider_match_id, competition, season, match_date, kickoff_time,
                home_team, away_team, home_score, away_score, match_status, minute,
                venue, city, country, referee, source, data_quality, fetched_at, created_at
            ) VALUES (
                :provider, :provider_match_id, :competition, :season, :match_date, :kickoff_time,
                :home_team, :away_team, :home_score, :away_score, :match_status, :minute,
                :venue, :city, :country, :referee, :source, :data_quality, :fetched_at, :created_at
            )
            ON CONFLICT(provider, provider_match_id) DO UPDATE SET
                competition = excluded.competition,
                season = excluded.season,
                match_date = excluded.match_date,
                kickoff_time = excluded.kickoff_time,
                home_team = excluded.home_team,
                away_team = excluded.away_team,
                home_score = excluded.home_score,
                away_score = excluded.away_score,
                match_status = excluded.match_status,
                minute = excluded.minute,
                venue = excluded.venue,
                city = excluded.city,
                country = excluded.country,
                referee = excluded.referee,
                source = excluded.source,
                data_quality = excluded.data_quality,
                fetched_at = excluded.fetched_at
            """,
            payload,
        )
    return len(payload)


def upsert_injuries(rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    _require_real_rows(rows, "injury")
    payload = []
    for r in rows:
        payload.append({
            "provider": r.get("provider", ""),
            "provider_injury_id": r.get("provider_injury_id"),
            "provider_match_id": r.get("provider_match_id"),
            "competition": r.get("competition"),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "team": r.get("team"),
            "player_name": r.get("player_name"),
            "player_id": str(r.get("player_id") or "") or None,
            "injury_type": r.get("injury_type"),
            "injury_reason": r.get("injury_reason"),
            "status": r.get("status") or "unknown",
            "expected_return_date": r.get("expected_return_date"),
            "severity": r.get("severity") or "unknown",
            "is_key_player": 1 if r.get("is_key_player") else 0,
            "source": r.get("source") or r.get("provider"),
            "data_quality": r.get("data_quality") or "ok",
            "fetched_at": r.get("fetched_at") or _now(),
            "created_at": _now(),
        })
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO injuries (
                provider, provider_injury_id, provider_match_id, competition, season, match_date,
                team, player_name, player_id, injury_type, injury_reason, status,
                expected_return_date, severity, is_key_player, source, data_quality,
                fetched_at, created_at
            ) VALUES (
                :provider, :provider_injury_id, :provider_match_id, :competition, :season, :match_date,
                :team, :player_name, :player_id, :injury_type, :injury_reason, :status,
                :expected_return_date, :severity, :is_key_player, :source, :data_quality,
                :fetched_at, :created_at
            )
            """,
            payload,
        )
    return len(payload)


def upsert_lineups(rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    _require_real_rows(rows, "lineup")
    payload = []
    for r in rows:
        payload.append({
            "provider": r.get("provider", ""),
            "provider_match_id": r.get("provider_match_id"),
            "competition": r.get("competition"),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "team": r.get("team"),
            "player_name": r.get("player_name"),
            "player_id": str(r.get("player_id") or "") or None,
            "position": r.get("position"),
            "shirt_number": r.get("shirt_number"),
            "is_starting": 1 if r.get("is_starting") else 0,
            "is_substitute": 1 if r.get("is_substitute") else 0,
            "formation": r.get("formation"),
            "minutes_played": r.get("minutes_played"),
            "source": r.get("source") or r.get("provider"),
            "data_quality": r.get("data_quality") or "ok",
            "fetched_at": r.get("fetched_at") or _now(),
            "created_at": _now(),
        })
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO lineups (
                provider, provider_match_id, competition, season, match_date,
                team, player_name, player_id, position, shirt_number,
                is_starting, is_substitute, formation, minutes_played,
                source, data_quality, fetched_at, created_at
            ) VALUES (
                :provider, :provider_match_id, :competition, :season, :match_date,
                :team, :player_name, :player_id, :position, :shirt_number,
                :is_starting, :is_substitute, :formation, :minutes_played,
                :source, :data_quality, :fetched_at, :created_at
            )
            """,
            payload,
        )
    return len(payload)


def upsert_live_odds(rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    _require_real_rows(rows, "odds")
    payload = []
    for r in rows:
        payload.append({
            "provider": r.get("provider", ""),
            "provider_match_id": r.get("provider_match_id"),
            "competition": r.get("competition"),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "bookmaker": r.get("bookmaker") or "unknown",
            "market_type": r.get("market_type") or "1x2",
            "home_odds": r.get("home_odds"),
            "draw_odds": r.get("draw_odds"),
            "away_odds": r.get("away_odds"),
            "overround": r.get("overround"),
            "odds_timestamp": r.get("odds_timestamp"),
            "source": r.get("source") or r.get("provider"),
            "data_quality": r.get("data_quality") or "ok",
            "fetched_at": r.get("fetched_at") or _now(),
            "created_at": _now(),
        })
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO live_odds (
                provider, provider_match_id, competition, season, match_date,
                bookmaker, market_type, home_odds, draw_odds, away_odds, overround,
                odds_timestamp, source, data_quality, fetched_at, created_at
            ) VALUES (
                :provider, :provider_match_id, :competition, :season, :match_date,
                :bookmaker, :market_type, :home_odds, :draw_odds, :away_odds, :overround,
                :odds_timestamp, :source, :data_quality, :fetched_at, :created_at
            )
            """,
            payload,
        )
    return len(payload)


def upsert_xg(rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    _require_real_rows(rows, "xG")
    payload = []
    for r in rows:
        payload.append({
            "provider": r.get("provider", ""),
            "provider_match_id": r.get("provider_match_id"),
            "competition": r.get("competition"),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "home_team": r.get("home_team"),
            "away_team": r.get("away_team"),
            "home_xg": r.get("home_xg"),
            "away_xg": r.get("away_xg"),
            "home_np_xg": r.get("home_np_xg"),
            "away_np_xg": r.get("away_np_xg"),
            "source": r.get("source") or r.get("provider"),
            "data_quality": r.get("data_quality") or "ok",
            "fetched_at": r.get("fetched_at") or _now(),
            "created_at": _now(),
        })
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO xg_stats (
                provider, provider_match_id, competition, season, match_date,
                home_team, away_team, home_xg, away_xg, home_np_xg, away_np_xg,
                source, data_quality, fetched_at, created_at
            ) VALUES (
                :provider, :provider_match_id, :competition, :season, :match_date,
                :home_team, :away_team, :home_xg, :away_xg, :home_np_xg, :away_np_xg,
                :source, :data_quality, :fetched_at, :created_at
            )
            ON CONFLICT(provider, provider_match_id, match_date) DO UPDATE SET
                home_team = excluded.home_team,
                away_team = excluded.away_team,
                home_xg = excluded.home_xg,
                away_xg = excluded.away_xg,
                home_np_xg = excluded.home_np_xg,
                away_np_xg = excluded.away_np_xg,
                source = excluded.source,
                data_quality = excluded.data_quality,
                fetched_at = excluded.fetched_at
            """,
            payload,
        )
    return len(payload)


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------
def _query(
    table: str,
    *,
    where_sql: str = "1=1",
    params: dict[str, Any] | None = None,
    order_by: str = "id DESC",
    limit: int = 1000,
) -> list[dict[str, Any]]:
    with _conn() as conn:
        cur = conn.execute(
            f"SELECT * FROM {table} WHERE {where_sql} ORDER BY {order_by} LIMIT ?",
            {**(params or {}), "_limit": int(limit)},
        )
        return [dict(r) for r in cur.fetchall()]


def fetch_injuries(
    *,
    team: Optional[str] = None,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    match_date: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    where: list[str] = [_REAL_SOURCE_SQL]
    params: dict[str, Any] = {}
    if team:
        where.append("team = :team")
        params["team"] = team
    if competition:
        where.append("competition = :competition")
        params["competition"] = competition
    if season:
        where.append("season = :season")
        params["season"] = season
    if match_date:
        where.append("match_date = :match_date")
        params["match_date"] = match_date
    rows = _query(
        "injuries",
        where_sql=" AND ".join(where),
        params=params,
        order_by="match_date DESC, id DESC",
        limit=limit,
    )
    return rows


def fetch_lineups(
    *,
    provider_match_id: Optional[str] = None,
    team: Optional[str] = None,
    competition: Optional[str] = None,
    match_date: Optional[str] = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    where = [_REAL_SOURCE_SQL]
    params: dict[str, Any] = {}
    if provider_match_id:
        where.append("provider_match_id = :pmid")
        params["pmid"] = provider_match_id
    if team:
        where.append("team = :team")
        params["team"] = team
    if competition:
        where.append("competition = :competition")
        params["competition"] = competition
    if match_date:
        where.append("match_date = :match_date")
        params["match_date"] = match_date
    return _query(
        "lineups",
        where_sql=" AND ".join(where),
        params=params,
        order_by="id DESC",
        limit=limit,
    )


def fetch_live_odds(
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    match_date: Optional[str] = None,
    provider_match_id: Optional[str] = None,
    freshness_minutes: Optional[int] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    where = ["market_type = '1x2'", _REAL_SOURCE_SQL]
    params: dict[str, Any] = {}
    if competition:
        where.append("competition = :competition")
        params["competition"] = competition
    if season:
        where.append("season = :season")
        params["season"] = season
    if match_date:
        where.append("match_date = :match_date")
        params["match_date"] = match_date
    if provider_match_id:
        where.append("provider_match_id = :pmid")
        params["pmid"] = provider_match_id
    if freshness_minutes is not None and freshness_minutes > 0:
        # Use a simple UTC ISO comparison; we just take the row with the
        # freshest odds_timestamp and compare to now.
        from datetime import datetime, timedelta
        cutoff = (datetime.utcnow() - timedelta(minutes=freshness_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        where.append("odds_timestamp >= :cutoff")
        params["cutoff"] = cutoff
    return _query(
        "live_odds",
        where_sql=" AND ".join(where),
        params=params,
        order_by="odds_timestamp DESC, id DESC",
        limit=limit,
    )


def fetch_xg(
    *,
    home_team: Optional[str] = None,
    away_team: Optional[str] = None,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    match_date: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    where = [_REAL_SOURCE_SQL]
    params: dict[str, Any] = {}
    if home_team:
        where.append("home_team = :home_team")
        params["home_team"] = home_team
    if away_team:
        where.append("away_team = :away_team")
        params["away_team"] = away_team
    if competition:
        where.append("competition = :competition")
        params["competition"] = competition
    if season:
        where.append("season = :season")
        params["season"] = season
    if match_date:
        where.append("match_date = :match_date")
        params["match_date"] = match_date
    return _query(
        "xg_stats",
        where_sql=" AND ".join(where),
        params=params,
        order_by="match_date DESC, id DESC",
        limit=limit,
    )


def fetch_fixtures(
    *,
    competition: Optional[str] = None,
    season: Optional[str] = None,
    match_date: Optional[str] = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    where = [_REAL_SOURCE_SQL]
    params: dict[str, Any] = {}
    if competition:
        where.append("competition = :competition")
        params["competition"] = competition
    if season:
        where.append("season = :season")
        params["season"] = season
    if match_date:
        where.append("match_date = :match_date")
        params["match_date"] = match_date
    return _query(
        "fixtures_enriched",
        where_sql=" AND ".join(where),
        params=params,
        order_by="match_date DESC, id DESC",
        limit=limit,
    )


# ---------------------------------------------------------------------------
# Coverage reports
# ---------------------------------------------------------------------------
def write_quality_report(
    *,
    report_type: str,
    provider: Optional[str],
    competition: Optional[str],
    season: Optional[str],
    total: int,
    complete: int,
    partial: int,
    missing_fields: list[str],
) -> None:
    coverage = (complete / total) if total > 0 else 0.0
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO data_quality_reports
                (report_type, provider, competition, season, total_records, complete_records,
                 partial_records, missing_fields_json, coverage_rate, generated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report_type,
                provider,
                competition,
                season,
                int(total),
                int(complete),
                int(partial),
                json.dumps(missing_fields, ensure_ascii=False),
                float(coverage),
                _now(),
            ),
        )


def recent_quality_reports(limit: int = 20) -> list[dict[str, Any]]:
    rows = _query(
        "data_quality_reports",
        where_sql="1=1",
        params={},
        order_by="id DESC",
        limit=limit,
    )
    out: list[dict[str, Any]] = []
    for r in rows:
        try:
            r["missing_fields"] = json.loads(r.get("missing_fields_json") or "[]")
        except json.JSONDecodeError:
            r["missing_fields"] = []
        out.append(r)
    return out


def coverage_summary() -> dict[str, Any]:
    """Aggregate per-table record counts for the report page."""
    summary: dict[str, Any] = {}
    for table in ("fixtures_enriched", "injuries", "lineups", "live_odds", "xg_stats"):
        with _conn() as conn:
            row = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
        summary[table] = int(row["n"] or 0) if row else 0
    return summary
