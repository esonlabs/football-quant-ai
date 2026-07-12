"""Bookmaker odds comparison helpers for the prediction page.

The service only displays odds that came from a real source: stored
`live_odds`, historical bookmaker columns in `matches`, or configured
free-tier provider APIs. Missing or invalid odds are omitted.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..enrichment import enrichment_storage

log = logging.getLogger(__name__)


BOOKMAKER_COLUMN_MAP = {
    "Bet365": ("B365H", "B365D", "B365A"),
    "Pinnacle": ("PH", "PD", "PA"),
    "William Hill": ("WHH", "WHD", "WHA"),
    "Betway": ("BWH", "BWD", "BWA"),
    "Interwetten": ("IWH", "IWD", "IWA"),
}


def normalise_bookmaker_rows(
    rows: list[dict[str, Any]],
    *,
    model_probabilities: dict[str, float],
) -> list[dict[str, Any]]:
    """Normalize raw 1X2 bookmaker rows for frontend comparison."""
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for row in rows:
        h = _valid_decimal(row.get("home_odds"))
        d = _valid_decimal(row.get("draw_odds"))
        a = _valid_decimal(row.get("away_odds"))
        if h is None or d is None or a is None:
            continue

        bookmaker = str(row.get("bookmaker") or row.get("title") or "Unknown").strip()
        provider = str(row.get("provider") or row.get("source") or "database").strip()
        key = (provider.lower(), bookmaker.lower())
        if key in seen:
            continue
        seen.add(key)

        raw = {"home": 1 / h, "draw": 1 / d, "away": 1 / a}
        raw_total = raw["home"] + raw["draw"] + raw["away"]
        implied = {
            "home": raw["home"] / raw_total,
            "draw": raw["draw"] / raw_total,
            "away": raw["away"] / raw_total,
        }
        edges = {
            "home": float(model_probabilities["home"]) - implied["home"],
            "draw": float(model_probabilities["draw"]) - implied["draw"],
            "away": float(model_probabilities["away"]) - implied["away"],
        }
        best_edge = max(edges, key=lambda k: edges[k])
        out.append({
            "bookmaker": bookmaker,
            "provider": provider,
            "home_odds": h,
            "draw_odds": d,
            "away_odds": a,
            "raw_implied_probabilities": raw,
            "implied_probabilities": implied,
            "edges": edges,
            "best_edge_outcome": best_edge,
            "best_edge": edges[best_edge],
            "overround": raw_total - 1,
            "odds_timestamp": row.get("odds_timestamp") or row.get("timestamp") or row.get("last_update"),
            "match_date": row.get("match_date"),
            "source_note": row.get("source_note") or "",
        })
    return sorted(out, key=lambda r: (r.get("bookmaker") == "Market Average", r["bookmaker"]))


def build_market_average(rows: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Build an average row from already-normalized bookmaker rows."""
    if not rows:
        return None
    homes = [float(r["home_odds"]) for r in rows if _valid_decimal(r.get("home_odds")) is not None]
    draws = [float(r["draw_odds"]) for r in rows if _valid_decimal(r.get("draw_odds")) is not None]
    aways = [float(r["away_odds"]) for r in rows if _valid_decimal(r.get("away_odds")) is not None]
    if not homes or not draws or not aways:
        return None
    return {
        "bookmaker": "Market Average",
        "provider": "aggregate",
        "home_odds": sum(homes) / len(homes),
        "draw_odds": sum(draws) / len(draws),
        "away_odds": sum(aways) / len(aways),
        "odds_timestamp": max((str(r.get("odds_timestamp") or "") for r in rows), default="") or None,
        "source_note": "各可用博彩公司 1X2 赔率的简单平均值。",
    }


def build_prediction_odds_comparison(
    db: Session,
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
    model_probabilities: dict[str, float],
) -> dict[str, Any]:
    """Return bookmaker odds rows ready for `PredictResponse`."""
    raw_rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    sources: list[str] = []

    # Prefer a fresh, match-linked cache entry. Network providers are only
    # called when no usable cached row exists, keeping prediction latency
    # predictable and avoiding unnecessary third-party requests.
    stored = _stored_live_rows(db, competition, home_team, away_team, match_date)
    if stored:
        raw_rows.extend(stored)
        sources.append("live_odds")

    if not stored and _refresh_enabled():
        fetched, fetch_warnings = _fetch_provider_rows(
            competition=competition,
            home_team=home_team,
            away_team=away_team,
            match_date=match_date,
        )
        raw_rows.extend(fetched)
        warnings.extend(fetch_warnings)
        if fetched:
            sources.append("provider_api")
            _persist_provider_rows(fetched)

    historical = _historical_bookmaker_rows(db, competition, home_team, away_team, match_date)
    if historical:
        raw_rows.extend(historical)
        sources.append("matches")

    rows = normalise_bookmaker_rows(raw_rows, model_probabilities=model_probabilities)
    avg = build_market_average(rows)
    if avg:
        rows.append(normalise_bookmaker_rows([avg], model_probabilities=model_probabilities)[0])

    if not rows:
        warnings.append("未找到可用的真实 1X2 赔率；不会用默认值或模拟值填充。")

    return {
        "available": bool(rows),
        "rows": rows,
        "source_count": len(rows),
        "sources": sorted(set(sources)),
        "refresh_enabled": _refresh_enabled(),
        "warnings": warnings,
        "disclaimer": "赔率仅来自公开/已配置数据源，仅作数据分析参考，不构成投注建议。",
    }


def _valid_decimal(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f or f <= 1.01:
        return None
    return f


def _refresh_enabled() -> bool:
    raw = os.environ.get("PREDICT_REFRESH_LIVE_ODDS", "false")
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _fetch_provider_rows(
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    from ..providers import provider_registry

    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    for provider in provider_registry.all_providers():
        if "odds" not in (getattr(provider, "capabilities", ()) or ()):
            continue
        if not provider.is_enabled():
            continue
        try:
            result = provider.get_odds(competition=competition, date=match_date)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"{provider.provider_name}: {exc}")
            continue
        if not result.success:
            warnings.append(f"{provider.provider_name}: {result.error or 'no_data'}")
            continue
        for row in result.data or []:
            if _row_matches(row, home_team=home_team, away_team=away_team, match_date=match_date):
                rows.append(dict(row))
    return rows, warnings


def _row_matches(
    row: dict[str, Any],
    *,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> bool:
    row_date = row.get("match_date")
    if match_date and row_date and str(row_date)[:10] != match_date:
        return False
    rh = str(row.get("home_team") or "").lower()
    ra = str(row.get("away_team") or "").lower()
    if not rh or not ra:
        return True
    return _name_match(home_team, rh) and _name_match(away_team, ra)


def _name_match(expected: str, candidate_lower: str) -> bool:
    e = expected.lower().strip()
    return e == candidate_lower or e in candidate_lower or candidate_lower in e


def _persist_provider_rows(rows: list[dict[str, Any]]) -> None:
    try:
        enrichment_storage.upsert_live_odds(rows)
    except Exception as exc:  # noqa: BLE001
        log.debug("persist provider odds failed: %s", exc)


def _stored_live_rows(
    db: Session,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> list[dict[str, Any]]:
    try:
        stale_minutes = max(1, int(os.environ.get("LIVE_ODDS_STALE_MINUTES", "30") or 30))
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=stale_minutes)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        sql = text("""
            SELECT lo.provider, lo.provider_match_id, lo.competition, lo.season,
                   lo.match_date, lo.bookmaker, lo.market_type,
                   lo.home_odds, lo.draw_odds, lo.away_odds, lo.overround,
                   lo.odds_timestamp, lo.source, fe.home_team, fe.away_team
            FROM live_odds lo
            LEFT JOIN fixtures_enriched fe
              ON fe.provider = lo.provider
             AND fe.provider_match_id = lo.provider_match_id
            WHERE lo.market_type = '1x2'
              AND lo.odds_timestamp >= :cutoff
              AND LOWER(COALESCE(lo.source, '')) NOT LIKE 'mock%'
              AND LOWER(COALESCE(lo.provider, '')) NOT LIKE 'mock%'
              AND (:competition IS NULL OR lo.competition = :competition)
              AND (:match_date IS NULL OR lo.match_date = :match_date)
              AND fe.provider_match_id IS NOT NULL
              AND (
                LOWER(fe.home_team) LIKE '%' || LOWER(:home_team) || '%'
                OR LOWER(:home_team) LIKE '%' || LOWER(fe.home_team) || '%'
              )
              AND (
                LOWER(fe.away_team) LIKE '%' || LOWER(:away_team) || '%'
                OR LOWER(:away_team) LIKE '%' || LOWER(fe.away_team) || '%'
              )
            ORDER BY lo.odds_timestamp DESC, lo.id DESC
            LIMIT 100
        """)
        rows = db.execute(sql, {
            "competition": competition,
            "match_date": match_date,
            "home_team": home_team,
            "away_team": away_team,
            "cutoff": cutoff,
        }).fetchall()
        return [dict(r._mapping) for r in rows]
    except Exception as exc:  # noqa: BLE001
        log.debug("stored live odds lookup failed: %s", exc)
        return []


def _historical_bookmaker_rows(
    db: Session,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> list[dict[str, Any]]:
    try:
        row = db.execute(text("""
            SELECT m.match_date, m.home_odds, m.draw_odds, m.away_odds,
                   m.B365H, m.B365D, m.B365A,
                   m.PH, m.PD, m.PA,
                   m.WHH, m.WHD, m.WHA,
                   m.BWH, m.BWD, m.BWA,
                   m.IWH, m.IWD, m.IWA
            FROM matches m
            JOIN competitions c ON m.competition_id = c.id
            JOIN teams th ON m.home_team_id = th.id
            JOIN teams ta ON m.away_team_id = ta.id
            WHERE c.name = :competition
              AND th.name = :home_team
              AND ta.name = :away_team
              AND (:match_date IS NULL OR m.match_date = :match_date)
            ORDER BY m.match_date DESC
            LIMIT 1
        """), {
            "competition": competition,
            "home_team": home_team,
            "away_team": away_team,
            "match_date": match_date,
        }).fetchone()
        if not row:
            return []
        data = dict(row._mapping)
        out: list[dict[str, Any]] = []
        if data.get("home_odds") and data.get("draw_odds") and data.get("away_odds"):
            out.append({
                "bookmaker": "Database Standard",
                "provider": "matches",
                "home_odds": data.get("home_odds"),
                "draw_odds": data.get("draw_odds"),
                "away_odds": data.get("away_odds"),
                "match_date": data.get("match_date"),
            })
        for bookmaker, cols in BOOKMAKER_COLUMN_MAP.items():
            h, d, a = (data.get(cols[0]), data.get(cols[1]), data.get(cols[2]))
            if h and d and a:
                out.append({
                    "bookmaker": bookmaker,
                    "provider": "matches",
                    "home_odds": h,
                    "draw_odds": d,
                    "away_odds": a,
                    "match_date": data.get("match_date"),
                })
        return out
    except Exception as exc:  # noqa: BLE001
        log.debug("historical bookmaker odds lookup failed: %s", exc)
        return []
