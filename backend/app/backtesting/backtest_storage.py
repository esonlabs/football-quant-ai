"""SQLite-backed storage for Phase 5 backtesting.

This module is responsible for:

1. Creating the four new tables (`backtest_runs`,
   `backtest_predictions`, `backtest_metrics`, `model_comparisons`,
   `calibration_results`) on first import. We use `CREATE TABLE IF
   NOT EXISTS` so re-running the script is safe.
2. Providing typed accessors used by the API and CLI scripts. All
   reads use parameterised SQL to avoid injection.

The schema mirrors the Pydantic models in
`backend/app/schemas/backtest.py`. We do NOT use the ORM models from
Phase 1 to keep the API layer independent of the fetcher's table
layout — same convention as `db/repositories.py`.

Important rules followed here:

- Predictions and metrics rows are always inserted with a `run_id`,
  which lets multiple backtest runs co-exist in the same database.
- We never delete a `backtest_runs` row by `run_id`; use the
  `status` field to mark a run as failed if needed.
- A run is considered "active" between `started_at` and
  `finished_at`. Concurrent runs are allowed but not recommended.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Run-id generation
# ---------------------------------------------------------------------------
def generate_run_id() -> str:
    """Return a run id of the form `bt_YYYYMMDD_HHMMSS_xxxx`.

    The trailing 4-character suffix is the first 4 hex chars of a
    uuid4 — short enough to be human-friendly, long enough to avoid
    collisions when the same second is reused.
    """
    return f"bt_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"


# ---------------------------------------------------------------------------
# Schema creation
# ---------------------------------------------------------------------------
_CREATE_TABLES_SQL: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS backtest_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT UNIQUE NOT NULL,
        competition TEXT NOT NULL,
        season_start TEXT NOT NULL,
        season_end TEXT NOT NULL,
        models TEXT NOT NULL,
        min_training_matches INTEGER NOT NULL,
        calibration_method TEXT NOT NULL,
        started_at TEXT,
        finished_at TEXT,
        status TEXT NOT NULL,
        total_candidate_matches INTEGER DEFAULT 0,
        tested_matches INTEGER DEFAULT 0,
        skipped_matches INTEGER DEFAULT 0,
        best_model_by_log_loss TEXT,
        best_model_by_accuracy TEXT,
        best_model_by_brier TEXT,
        report_path TEXT,
        notes TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_predictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        model_name TEXT NOT NULL,
        competition TEXT NOT NULL,
        season TEXT,
        match_date TEXT,
        home_team TEXT,
        away_team TEXT,
        actual_result TEXT,
        predicted_result TEXT,
        home_win_probability REAL,
        draw_probability REAL,
        away_win_probability REAL,
        is_correct INTEGER,
        log_loss REAL,
        brier_score REAL,
        training_matches_used INTEGER DEFAULT 0,
        data_quality TEXT,
        skipped INTEGER DEFAULT 0,
        skipped_reason TEXT,
        home_odds REAL,
        draw_odds REAL,
        away_odds REAL,
        overround REAL,
        raw_implied_home REAL,
        raw_implied_draw REAL,
        raw_implied_away REAL,
        normalized_implied_home REAL,
        normalized_implied_draw REAL,
        normalized_implied_away REAL,
        home_edge REAL,
        draw_edge REAL,
        away_edge REAL,
        home_ev REAL,
        draw_ev REAL,
        away_ev REAL,
        home_kelly_fraction REAL,
        draw_kelly_fraction REAL,
        away_kelly_fraction REAL,
        best_value_outcome TEXT,
        signal_level TEXT,
        risk_level TEXT,
        created_at TEXT,
        FOREIGN KEY (run_id) REFERENCES backtest_runs(run_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_bt_predictions_run
        ON backtest_predictions(run_id, model_name)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_bt_predictions_season
        ON backtest_predictions(run_id, season)
    """,
    """
    CREATE TABLE IF NOT EXISTS backtest_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        model_name TEXT NOT NULL,
        total_matches INTEGER DEFAULT 0,
        tested_matches INTEGER DEFAULT 0,
        skipped_matches INTEGER DEFAULT 0,
        accuracy REAL,
        home_win_accuracy REAL,
        draw_accuracy REAL,
        away_win_accuracy REAL,
        log_loss REAL,
        brier_score REAL,
        ranked_probability_score REAL,
        expected_calibration_error REAL,
        maximum_calibration_error REAL,
        home_win_count INTEGER DEFAULT 0,
        draw_count INTEGER DEFAULT 0,
        away_win_count INTEGER DEFAULT 0,
        home_win_hit_rate REAL,
        draw_hit_rate REAL,
        away_win_hit_rate REAL,
        home_win_average_probability REAL,
        draw_average_probability REAL,
        away_win_average_probability REAL,
        average_confidence REAL,
        overconfidence_gap REAL,
        created_at TEXT,
        FOREIGN KEY (run_id) REFERENCES backtest_runs(run_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS model_comparisons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        model_name TEXT NOT NULL,
        tested_matches INTEGER DEFAULT 0,
        accuracy REAL,
        log_loss REAL,
        brier_score REAL,
        expected_calibration_error REAL,
        home_win_hit_rate REAL,
        draw_hit_rate REAL,
        away_win_hit_rate REAL,
        average_confidence REAL,
        overconfidence_gap REAL,
        best_model_by_log_loss INTEGER DEFAULT 0,
        best_model_by_accuracy INTEGER DEFAULT 0,
        best_model_by_brier INTEGER DEFAULT 0,
        note TEXT,
        created_at TEXT,
        FOREIGN KEY (run_id) REFERENCES backtest_runs(run_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS calibration_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        model_name TEXT NOT NULL,
        calibration_method TEXT NOT NULL,
        enabled INTEGER DEFAULT 0,
        note TEXT,
        before_log_loss REAL,
        before_brier REAL,
        before_ece REAL,
        after_log_loss REAL,
        after_brier REAL,
        after_ece REAL,
        buckets_json TEXT,
        created_at TEXT,
        FOREIGN KEY (run_id) REFERENCES backtest_runs(run_id)
    )
    """,
]


def ensure_tables(engine: Optional[Engine]) -> None:
    """Create the backtest tables if they don't exist yet.

    Safe to call repeatedly. We swallow no errors: if the database is
    not writable (e.g. file permissions), we want the failure to
    bubble up to the caller.
    """
    if engine is None:
        log.warning("ensure_tables: no engine; skipping")
        return
    with engine.begin() as conn:
        for ddl in _CREATE_TABLES_SQL:
            conn.execute(text(ddl))
    log.info("backtest tables ensured")


# ---------------------------------------------------------------------------
# Run-level writes
# ---------------------------------------------------------------------------
def insert_run(
    db: Session,
    *,
    run_id: str,
    competition: str,
    season_start: str,
    season_end: str,
    models: Iterable[str],
    min_training_matches: int,
    calibration_method: str,
    started_at: str,
    notes: Optional[str] = None,
) -> None:
    """Create a new `backtest_runs` row in `running` status."""
    db.execute(
        text("""
            INSERT INTO backtest_runs (
                run_id, competition, season_start, season_end, models,
                min_training_matches, calibration_method, started_at,
                status, notes
            ) VALUES (
                :run_id, :competition, :season_start, :season_end, :models,
                :min_training_matches, :calibration_method, :started_at,
                'running', :notes
            )
        """),
        {
            "run_id": run_id,
            "competition": competition,
            "season_start": season_start,
            "season_end": season_end,
            "models": ",".join(models),
            "min_training_matches": int(min_training_matches),
            "calibration_method": calibration_method,
            "started_at": started_at,
            "notes": notes,
        },
    )
    db.commit()


def finalize_run(
    db: Session,
    *,
    run_id: str,
    status: str,
    finished_at: str,
    total_candidate_matches: int,
    tested_matches: int,
    skipped_matches: int,
    best_model_by_log_loss: Optional[str] = None,
    best_model_by_accuracy: Optional[str] = None,
    best_model_by_brier: Optional[str] = None,
    report_path: Optional[str] = None,
) -> None:
    """Update a run's terminal status and aggregate counts."""
    db.execute(
        text("""
            UPDATE backtest_runs
               SET status = :status,
                   finished_at = :finished_at,
                   total_candidate_matches = :total_candidate_matches,
                   tested_matches = :tested_matches,
                   skipped_matches = :skipped_matches,
                   best_model_by_log_loss = :best_logloss,
                   best_model_by_accuracy = :best_acc,
                   best_model_by_brier = :best_brier,
                   report_path = :report_path
             WHERE run_id = :run_id
        """),
        {
            "status": status,
            "finished_at": finished_at,
            "total_candidate_matches": int(total_candidate_matches),
            "tested_matches": int(tested_matches),
            "skipped_matches": int(skipped_matches),
            "best_logloss": best_model_by_log_loss,
            "best_acc": best_model_by_accuracy,
            "best_brier": best_model_by_brier,
            "report_path": report_path,
            "run_id": run_id,
        },
    )
    db.commit()


# ---------------------------------------------------------------------------
# Per-prediction writes
# ---------------------------------------------------------------------------
def insert_predictions(db: Session, rows: Iterable[dict[str, Any]]) -> int:
    """Bulk-insert backtest prediction rows.

    Returns the number of rows written. We rely on `executemany` via
    SQLAlchemy 2.x for speed; for typical backtest sizes (a few
    thousand rows) this is fast enough.
    """
    rows = list(rows)
    if not rows:
        return 0
    payload = [
        {
            "run_id": r["run_id"],
            "model_name": r["model_name"],
            "competition": r.get("competition", ""),
            "season": r.get("season"),
            "match_date": r.get("match_date"),
            "home_team": r.get("home_team"),
            "away_team": r.get("away_team"),
            "actual_result": r.get("actual_result"),
            "predicted_result": r.get("predicted_result"),
            "home_win_probability": r.get("home_win_probability"),
            "draw_probability": r.get("draw_probability"),
            "away_win_probability": r.get("away_win_probability"),
            "is_correct": 1 if r.get("is_correct") else 0 if r.get("is_correct") is False else None,
            "log_loss": r.get("log_loss"),
            "brier_score": r.get("brier_score"),
            "training_matches_used": int(r.get("training_matches_used", 0) or 0),
            "data_quality": r.get("data_quality"),
            "skipped": 1 if r.get("skipped") else 0,
            "skipped_reason": r.get("skipped_reason"),
            "home_odds": r.get("home_odds"),
            "draw_odds": r.get("draw_odds"),
            "away_odds": r.get("away_odds"),
            "overround": r.get("overround"),
            "raw_implied_home": r.get("raw_implied_home"),
            "raw_implied_draw": r.get("raw_implied_draw"),
            "raw_implied_away": r.get("raw_implied_away"),
            "normalized_implied_home": r.get("normalized_implied_home"),
            "normalized_implied_draw": r.get("normalized_implied_draw"),
            "normalized_implied_away": r.get("normalized_implied_away"),
            "home_edge": r.get("home_edge"),
            "draw_edge": r.get("draw_edge"),
            "away_edge": r.get("away_edge"),
            "home_ev": r.get("home_ev"),
            "draw_ev": r.get("draw_ev"),
            "away_ev": r.get("away_ev"),
            "home_kelly_fraction": r.get("home_kelly_fraction"),
            "draw_kelly_fraction": r.get("draw_kelly_fraction"),
            "away_kelly_fraction": r.get("away_kelly_fraction"),
            "best_value_outcome": r.get("best_value_outcome"),
            "signal_level": r.get("signal_level"),
            "risk_level": r.get("risk_level"),
            "created_at": r.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
        }
        for r in rows
    ]
    db.execute(
        text("""
            INSERT INTO backtest_predictions (
                run_id, model_name, competition, season, match_date,
                home_team, away_team, actual_result, predicted_result,
                home_win_probability, draw_probability, away_win_probability,
                is_correct, log_loss, brier_score, training_matches_used,
                data_quality, skipped, skipped_reason,
                home_odds, draw_odds, away_odds, overround,
                raw_implied_home, raw_implied_draw, raw_implied_away,
                normalized_implied_home, normalized_implied_draw, normalized_implied_away,
                home_edge, draw_edge, away_edge, home_ev, draw_ev, away_ev,
                home_kelly_fraction, draw_kelly_fraction, away_kelly_fraction,
                best_value_outcome, signal_level, risk_level,
                created_at
            ) VALUES (
                :run_id, :model_name, :competition, :season, :match_date,
                :home_team, :away_team, :actual_result, :predicted_result,
                :home_win_probability, :draw_probability, :away_win_probability,
                :is_correct, :log_loss, :brier_score, :training_matches_used,
                :data_quality, :skipped, :skipped_reason,
                :home_odds, :draw_odds, :away_odds, :overround,
                :raw_implied_home, :raw_implied_draw, :raw_implied_away,
                :normalized_implied_home, :normalized_implied_draw, :normalized_implied_away,
                :home_edge, :draw_edge, :away_edge, :home_ev, :draw_ev, :away_ev,
                :home_kelly_fraction, :draw_kelly_fraction, :away_kelly_fraction,
                :best_value_outcome, :signal_level, :risk_level,
                :created_at
            )
        """),
        payload,
    )
    db.commit()
    return len(payload)


def insert_metrics(db: Session, rows: Iterable[dict[str, Any]]) -> int:
    """Bulk-insert per-model metrics rows."""
    rows = list(rows)
    if not rows:
        return 0
    payload = [
        {
            "run_id": r["run_id"],
            "model_name": r["model_name"],
            "total_matches": int(r.get("total_matches", 0) or 0),
            "tested_matches": int(r.get("tested_matches", 0) or 0),
            "skipped_matches": int(r.get("skipped_matches", 0) or 0),
            "accuracy": r.get("accuracy"),
            "home_win_accuracy": r.get("home_win_accuracy"),
            "draw_accuracy": r.get("draw_accuracy"),
            "away_win_accuracy": r.get("away_win_accuracy"),
            "log_loss": r.get("log_loss"),
            "brier_score": r.get("brier_score"),
            "ranked_probability_score": r.get("ranked_probability_score"),
            "expected_calibration_error": r.get("expected_calibration_error"),
            "maximum_calibration_error": r.get("maximum_calibration_error"),
            "home_win_count": int(r.get("home_win_count", 0) or 0),
            "draw_count": int(r.get("draw_count", 0) or 0),
            "away_win_count": int(r.get("away_win_count", 0) or 0),
            "home_win_hit_rate": r.get("home_win_hit_rate"),
            "draw_hit_rate": r.get("draw_hit_rate"),
            "away_win_hit_rate": r.get("away_win_hit_rate"),
            "home_win_average_probability": r.get("home_win_average_probability"),
            "draw_average_probability": r.get("draw_average_probability"),
            "away_win_average_probability": r.get("away_win_average_probability"),
            "average_confidence": r.get("average_confidence"),
            "overconfidence_gap": r.get("overconfidence_gap"),
            "created_at": r.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
        }
        for r in rows
    ]
    db.execute(
        text("""
            INSERT INTO backtest_metrics (
                run_id, model_name, total_matches, tested_matches, skipped_matches,
                accuracy, home_win_accuracy, draw_accuracy, away_win_accuracy,
                log_loss, brier_score, ranked_probability_score,
                expected_calibration_error, maximum_calibration_error,
                home_win_count, draw_count, away_win_count,
                home_win_hit_rate, draw_hit_rate, away_win_hit_rate,
                home_win_average_probability, draw_average_probability, away_win_average_probability,
                average_confidence, overconfidence_gap, created_at
            ) VALUES (
                :run_id, :model_name, :total_matches, :tested_matches, :skipped_matches,
                :accuracy, :home_win_accuracy, :draw_accuracy, :away_win_accuracy,
                :log_loss, :brier_score, :ranked_probability_score,
                :expected_calibration_error, :maximum_calibration_error,
                :home_win_count, :draw_count, :away_win_count,
                :home_win_hit_rate, :draw_hit_rate, :away_win_hit_rate,
                :home_win_average_probability, :draw_average_probability, :away_win_average_probability,
                :average_confidence, :overconfidence_gap, :created_at
            )
        """),
        payload,
    )
    db.commit()
    return len(payload)


def insert_comparisons(db: Session, rows: Iterable[dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    payload = [
        {
            "run_id": r["run_id"],
            "model_name": r["model_name"],
            "tested_matches": int(r.get("tested_matches", 0) or 0),
            "accuracy": r.get("accuracy"),
            "log_loss": r.get("log_loss"),
            "brier_score": r.get("brier_score"),
            "expected_calibration_error": r.get("expected_calibration_error"),
            "home_win_hit_rate": r.get("home_win_hit_rate"),
            "draw_hit_rate": r.get("draw_hit_rate"),
            "away_win_hit_rate": r.get("away_win_hit_rate"),
            "average_confidence": r.get("average_confidence"),
            "overconfidence_gap": r.get("overconfidence_gap"),
            "best_model_by_log_loss": 1 if r.get("best_model_by_log_loss") else 0,
            "best_model_by_accuracy": 1 if r.get("best_model_by_accuracy") else 0,
            "best_model_by_brier": 1 if r.get("best_model_by_brier") else 0,
            "note": r.get("note") or "",
            "created_at": r.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
        }
        for r in rows
    ]
    db.execute(
        text("""
            INSERT INTO model_comparisons (
                run_id, model_name, tested_matches, accuracy, log_loss, brier_score,
                expected_calibration_error, home_win_hit_rate, draw_hit_rate,
                away_win_hit_rate, average_confidence, overconfidence_gap,
                best_model_by_log_loss, best_model_by_accuracy, best_model_by_brier,
                note, created_at
            ) VALUES (
                :run_id, :model_name, :tested_matches, :accuracy, :log_loss, :brier_score,
                :expected_calibration_error, :home_win_hit_rate, :draw_hit_rate,
                :away_win_hit_rate, :average_confidence, :overconfidence_gap,
                :best_model_by_log_loss, :best_model_by_accuracy, :best_model_by_brier,
                :note, :created_at
            )
        """),
        payload,
    )
    db.commit()
    return len(payload)


def insert_calibration(db: Session, row: dict[str, Any]) -> None:
    """Insert a single calibration result row.

    `buckets_json` is a JSON string holding the per-bucket counts
    before/after calibration. We store it as text so the schema stays
    portable across SQLite versions.
    """
    import json as _json

    db.execute(
        text("""
            INSERT INTO calibration_results (
                run_id, model_name, calibration_method, enabled, note,
                before_log_loss, before_brier, before_ece,
                after_log_loss, after_brier, after_ece,
                buckets_json, created_at
            ) VALUES (
                :run_id, :model_name, :calibration_method, :enabled, :note,
                :before_log_loss, :before_brier, :before_ece,
                :after_log_loss, :after_brier, :after_ece,
                :buckets_json, :created_at
            )
        """),
        {
            "run_id": row["run_id"],
            "model_name": row["model_name"],
            "calibration_method": row.get("calibration_method", "none"),
            "enabled": 1 if row.get("enabled") else 0,
            "note": row.get("note", ""),
            "before_log_loss": row.get("before", {}).get("log_loss"),
            "before_brier": row.get("before", {}).get("brier_score"),
            "before_ece": row.get("before", {}).get("expected_calibration_error"),
            "after_log_loss": row.get("after", {}).get("log_loss"),
            "after_brier": row.get("after", {}).get("brier_score"),
            "after_ece": row.get("after", {}).get("expected_calibration_error"),
            "buckets_json": _json.dumps(row.get("buckets") or {}, ensure_ascii=False),
            "created_at": row.get("created_at") or datetime.utcnow().isoformat(timespec="seconds"),
        },
    )
    db.commit()


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------
def list_runs(db: Session, *, limit: int = 50) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = db.execute(
        text("""
            SELECT run_id, competition, season_start, season_end, models,
                   min_training_matches, calibration_method, started_at, finished_at,
                   status, total_candidate_matches, tested_matches, skipped_matches,
                   best_model_by_log_loss, best_model_by_accuracy, best_model_by_brier,
                   report_path, notes
              FROM backtest_runs
             ORDER BY id DESC
             LIMIT :limit
        """),
        {"limit": int(limit)},
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        m = dict(r._mapping)
        if m.get("models"):
            m["models"] = [x for x in m["models"].split(",") if x]
        out.append(m)
    return out


def get_run(db: Session, run_id: str) -> Optional[dict[str, Any]]:
    if db is None:
        return None
    r = db.execute(
        text("""
            SELECT run_id, competition, season_start, season_end, models,
                   min_training_matches, calibration_method, started_at, finished_at,
                   status, total_candidate_matches, tested_matches, skipped_matches,
                   best_model_by_log_loss, best_model_by_accuracy, best_model_by_brier,
                   report_path, notes
              FROM backtest_runs
             WHERE run_id = :rid
        """),
        {"rid": run_id},
    ).fetchone()
    if not r:
        return None
    m = dict(r._mapping)
    if m.get("models"):
        m["models"] = [x for x in m["models"].split(",") if x]
    return m


def list_predictions(
    db: Session,
    run_id: str,
    *,
    model_name: Optional[str] = None,
    season: Optional[str] = None,
    team: Optional[str] = None,
    only_wrong: bool = False,
    limit: int = 200,
    offset: int = 0,
) -> dict[str, Any]:
    if db is None:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    where = ["run_id = :run_id", "skipped = 0"]
    params: dict[str, Any] = {
        "run_id": run_id, "limit": int(limit), "offset": int(offset),
    }
    if model_name:
        where.append("model_name = :model_name")
        params["model_name"] = model_name
    if season:
        where.append("season = :season")
        params["season"] = season
    if team:
        where.append("(home_team = :team OR away_team = :team)")
        params["team"] = team
    if only_wrong:
        where.append("is_correct = 0")
    where_sql = " AND ".join(where)
    total = int(db.execute(
        text(f"SELECT COUNT(*) FROM backtest_predictions WHERE {where_sql}"),
        params,
    ).scalar() or 0)
    rows = db.execute(
        text(f"""
            SELECT run_id, model_name, competition, season, match_date,
                   home_team, away_team, actual_result, predicted_result,
                   home_win_probability, draw_probability, away_win_probability,
                   is_correct, log_loss, brier_score, training_matches_used,
                   data_quality, skipped, skipped_reason,
                   home_odds, draw_odds, away_odds, overround,
                   raw_implied_home, raw_implied_draw, raw_implied_away,
                   normalized_implied_home, normalized_implied_draw, normalized_implied_away,
                   home_edge, draw_edge, away_edge, home_ev, draw_ev, away_ev,
                   home_kelly_fraction, draw_kelly_fraction, away_kelly_fraction,
                   best_value_outcome, signal_level, risk_level,
                   created_at
              FROM backtest_predictions
             WHERE {where_sql}
             ORDER BY match_date ASC, id ASC
             LIMIT :limit OFFSET :offset
        """),
        params,
    ).fetchall()
    items = [dict(r._mapping) for r in rows]
    for it in items:
        if it.get("is_correct") is not None:
            it["is_correct"] = bool(it["is_correct"])
        if it.get("skipped") is not None:
            it["skipped"] = bool(it["skipped"])
    return {"items": items, "total": total, "limit": int(limit), "offset": int(offset)}


def list_metrics(db: Session, run_id: str) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = db.execute(
        text("""
            SELECT run_id, model_name, total_matches, tested_matches, skipped_matches,
                   accuracy, home_win_accuracy, draw_accuracy, away_win_accuracy,
                   log_loss, brier_score, ranked_probability_score,
                   expected_calibration_error, maximum_calibration_error,
                   home_win_count, draw_count, away_win_count,
                   home_win_hit_rate, draw_hit_rate, away_win_hit_rate,
                   home_win_average_probability, draw_average_probability, away_win_average_probability,
                   average_confidence, overconfidence_gap, created_at
              FROM backtest_metrics
             WHERE run_id = :rid
             ORDER BY model_name ASC
        """),
        {"rid": run_id},
    ).fetchall()
    return [dict(r._mapping) for r in rows]


def list_comparisons(db: Session, run_id: str) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = db.execute(
        text("""
            SELECT run_id, model_name, tested_matches, accuracy, log_loss, brier_score,
                   expected_calibration_error, home_win_hit_rate, draw_hit_rate,
                   away_win_hit_rate, average_confidence, overconfidence_gap,
                   best_model_by_log_loss, best_model_by_accuracy, best_model_by_brier,
                   note, created_at
              FROM model_comparisons
             WHERE run_id = :rid
             ORDER BY model_name ASC
        """),
        {"rid": run_id},
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        m = dict(r._mapping)
        m["best_model_by_log_loss"] = bool(m.get("best_model_by_log_loss") or 0)
        m["best_model_by_accuracy"] = bool(m.get("best_model_by_accuracy") or 0)
        m["best_model_by_brier"] = bool(m.get("best_model_by_brier") or 0)
        out.append(m)
    return out


def list_calibrations(db: Session, run_id: str) -> list[dict[str, Any]]:
    if db is None:
        return []
    import json as _json

    rows = db.execute(
        text("""
            SELECT run_id, model_name, calibration_method, enabled, note,
                   before_log_loss, before_brier, before_ece,
                   after_log_loss, after_brier, after_ece,
                   buckets_json, created_at
              FROM calibration_results
             WHERE run_id = :rid
             ORDER BY model_name ASC
        """),
        {"rid": run_id},
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        m = dict(r._mapping)
        m["enabled"] = bool(m.get("enabled") or 0)
        m["before"] = {
            "log_loss": m.pop("before_log_loss"),
            "brier_score": m.pop("before_brier"),
            "expected_calibration_error": m.pop("before_ece"),
        }
        m["after"] = {
            "log_loss": m.pop("after_log_loss"),
            "brier_score": m.pop("after_brier"),
            "expected_calibration_error": m.pop("after_ece"),
        }
        try:
            m["buckets"] = _json.loads(m.pop("buckets_json") or "{}")
        except Exception:
            m["buckets"] = {}
        out.append(m)
    return out
