"""Build the SQLite database from the cleaned CSV.

Tables
------
- competitions (id, name[unique], country, league_code)
- teams        (id, name[unique], country, competition_id?)
- matches      (one row per match, FKs to competitions and teams)
- coverage_logs(per (source, competition, season) outcome from fetchers)

Behaviour
---------
- Idempotent: drops and recreates all tables on each run.
- Uses SQLAlchemy ORM (`schemas.Base`).
- Writes to `data/football_quant_ai.sqlite` atomically (tmp + rename).
- Reads sidecar summary JSONs to populate `coverage_logs`.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date, datetime
import datetime as _dt_module
_DT_UTC = _dt_module.UTC
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils, schemas  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, schemas  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("build_database")


DATETIME_COLS = ("created_at",)
DATE_COLS = ("match_date",)
INT_COLS = (
    "home_score", "away_score",
    "half_time_home_score", "half_time_away_score",
    "home_shots", "away_shots",
    "home_shots_on_target", "away_shots_on_target",
    "home_corners", "away_corners",
    "home_fouls", "away_fouls",
    "home_yellow_cards", "away_yellow_cards",
    "home_red_cards", "away_red_cards",
    "tournament_year",
)
FLOAT_COLS = ("home_xg", "away_xg", "home_odds", "draw_odds", "away_odds")


def _to_python(value: Any, target: str) -> Any:
    """Convert an arbitrary pandas/numpy value to a Python-native value."""
    if value is None:
        return None
    if isinstance(value, float) and np.isnan(value):
        return None
    if pd.isna(value):
        return None
    if target in INT_COLS:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
    if target in FLOAT_COLS:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    if target in DATE_COLS:
        if isinstance(value, (date, datetime)):
            return value.date() if isinstance(value, datetime) else value
        if isinstance(value, str) and value:
            try:
                return datetime.strptime(value, "%Y-%m-%d").date()
            except ValueError:
                return None
        return None
    if target in DATETIME_COLS:
        if isinstance(value, datetime):
            return value
        if isinstance(value, str) and value:
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                return None
        return None
    # default: string
    if isinstance(value, str):
        return value.strip() or None
    return str(value)


# ---------------------------------------------------------------------------
# Reference-data upserts
# ---------------------------------------------------------------------------
def _upsert_competition(session: Session, name: str, country: Optional[str], league_code: Optional[str]) -> int:
    row = session.query(schemas.Competition).filter_by(name=name).one_or_none()
    if row is None:
        row = schemas.Competition(name=name, country=country, league_code=league_code)
        session.add(row)
        session.flush()
    else:
        # Fill in any newly-discovered metadata.
        if country and not row.country:
            row.country = country
        if league_code and not row.league_code:
            row.league_code = league_code
    return row.id


def _upsert_team(session: Session, name: Optional[str], country: Optional[str]) -> Optional[int]:
    if not name:
        return None
    if not isinstance(name, str):
        return None
    s = name.strip()
    if not s:
        return None
    row = session.query(schemas.Team).filter_by(name=s).one_or_none()
    if row is None:
        row = schemas.Team(name=s, country=country)
        session.add(row)
        session.flush()
    elif country and not row.country:
        row.country = country
    return row.id


# ---------------------------------------------------------------------------
# Matches
# ---------------------------------------------------------------------------
def _insert_matches(session: Session, df: pd.DataFrame) -> int:
    if df is None or df.empty:
        return 0
    inserted = 0
    for _, row in df.iterrows():
        try:
            comp_name = row.get("competition") or "Unknown"
            comp_country = row.get("country") if pd.notna(row.get("country")) else None
            comp_league_code = row.get("league_code") if pd.notna(row.get("league_code")) else None
            comp_id = _upsert_competition(session, str(comp_name), comp_country, comp_league_code)

            home_id = _upsert_team(session, row.get("home_team"), comp_country)
            away_id = _upsert_team(session, row.get("away_team"), comp_country)

            # Date: prefer match_date, else date.
            md_raw = row.get("match_date")
            if pd.isna(md_raw) or not md_raw:
                md_raw = row.get("date")
            match_date = _to_python(md_raw, "match_date")

            created_at_raw = row.get("created_at") or io_utils.now_iso()
            created_at = _to_python(created_at_raw, "created_at") or datetime.now(_DT_UTC).replace(tzinfo=None)

            m = schemas.Match(
                competition_id=comp_id,
                season=(str(row.get("season")).strip() if pd.notna(row.get("season")) else None),
                tournament_year=_to_python(row.get("tournament_year"), "tournament_year"),
                round=(str(row.get("round")).strip() if pd.notna(row.get("round")) else None),
                match_date=match_date,
                home_team_id=home_id,
                away_team_id=away_id,
                home_score=_to_python(row.get("home_score"), "home_score"),
                away_score=_to_python(row.get("away_score"), "away_score"),
                full_time_result=(str(row.get("full_time_result")).strip() if pd.notna(row.get("full_time_result")) else None),
                half_time_home_score=_to_python(row.get("half_time_home_score"), "half_time_home_score"),
                half_time_away_score=_to_python(row.get("half_time_away_score"), "half_time_away_score"),
                half_time_result=(str(row.get("half_time_result")).strip() if pd.notna(row.get("half_time_result")) else None),
                home_shots=_to_python(row.get("home_shots"), "home_shots"),
                away_shots=_to_python(row.get("away_shots"), "away_shots"),
                home_shots_on_target=_to_python(row.get("home_shots_on_target"), "home_shots_on_target"),
                away_shots_on_target=_to_python(row.get("away_shots_on_target"), "away_shots_on_target"),
                home_corners=_to_python(row.get("home_corners"), "home_corners"),
                away_corners=_to_python(row.get("away_corners"), "away_corners"),
                home_fouls=_to_python(row.get("home_fouls"), "home_fouls"),
                away_fouls=_to_python(row.get("away_fouls"), "away_fouls"),
                home_yellow_cards=_to_python(row.get("home_yellow_cards"), "home_yellow_cards"),
                away_yellow_cards=_to_python(row.get("away_yellow_cards"), "away_yellow_cards"),
                home_red_cards=_to_python(row.get("home_red_cards"), "home_red_cards"),
                away_red_cards=_to_python(row.get("away_red_cards"), "away_red_cards"),
                home_xg=_to_python(row.get("home_xg"), "home_xg"),
                away_xg=_to_python(row.get("away_xg"), "away_xg"),
                home_odds=_to_python(row.get("home_odds"), "home_odds"),
                draw_odds=_to_python(row.get("draw_odds"), "draw_odds"),
                away_odds=_to_python(row.get("away_odds"), "away_odds"),
                stadium=(str(row.get("stadium")).strip() if pd.notna(row.get("stadium")) else None),
                city=(str(row.get("city")).strip() if pd.notna(row.get("city")) else None),
                country=(str(row.get("country")).strip() if pd.notna(row.get("country")) else None),
                source=(str(row.get("source")).strip() if pd.notna(row.get("source")) else None),
                data_quality=(str(row.get("data_quality")).strip() if pd.notna(row.get("data_quality")) else None),
                created_at=created_at,
            )
            session.add(m)
            inserted += 1
        except Exception as exc:  # noqa: BLE001
            log.warning("Skipping a row: %s", exc)
            session.rollback()
            continue
        # Periodic commit to keep the transaction small.
        if inserted % 1000 == 0:
            session.commit()
    session.commit()
    return inserted


# ---------------------------------------------------------------------------
# Coverage logs
# ---------------------------------------------------------------------------
def _write_coverage_logs(session: Session, summary: dict[str, Any], source: str) -> int:
    written = 0
    if not summary:
        return 0
    if source == "openfootball":
        for year in summary.get("fetched_years", []):
            fields_present = list((summary.get("field_coverage") or {}).keys())
            log_row = schemas.CoverageLog(
                source=source,
                competition="World Cup",
                season=str(year),
                status="scheduled" if year in summary.get("scheduled_years", []) else "ok",
                fields_present=json.dumps(fields_present, ensure_ascii=False),
                message="fetched from openfootball worldcup.json",
            )
            session.add(log_row)
            written += 1
        for year in summary.get("missing_years", []):
            log_row = schemas.CoverageLog(
                source=source,
                competition="World Cup",
                season=str(year),
                status="missing",
                fields_present=None,
                message="year not present in master JSON and per-year fallback failed",
            )
            session.add(log_row)
            written += 1
        for fail in summary.get("failed_years", []):
            year = fail.get("year") if isinstance(fail, dict) else fail
            err = fail.get("error") if isinstance(fail, dict) else None
            log_row = schemas.CoverageLog(
                source=source,
                competition="World Cup",
                season=str(year),
                status="failed",
                fields_present=None,
                message=str(err) if err else "year processing failed",
            )
            session.add(log_row)
            written += 1
    elif source == "football-data.co.uk":
        for code, lg in (summary.get("leagues") or {}).items():
            for s in lg.get("seasons", []):
                status = s.get("status", "missing")
                log_row = schemas.CoverageLog(
                    source=source,
                    competition=lg.get("competition") or code,
                    season=s.get("season") or s.get("yyzz") or "",
                    status=status,
                    fields_present=json.dumps(list((summary.get("field_coverage") or {}).keys())),
                    row_count=s.get("rows") if status == "ok" else None,
                    message=(f"url={s.get('url')}; error={s.get('error')}" if status != "ok" else f"url={s.get('url')}"),
                )
                session.add(log_row)
                written += 1
    session.commit()
    return written


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> dict[str, Any]:
    log.info("=== build_database starting ===")
    io_utils.ensure_dir(config.DATA_DIR)

    df = io_utils.read_csv_robust(config.ALL_MATCHES_CSV)
    if df is None:
        log.error("all_matches.csv missing or unreadable; nothing to insert")
        df = pd.DataFrame(columns=schemas.STANDARD_MATCH_SCHEMA)

    # Build engine to a tmp file, then rename.
    tmp_db = config.DB_PATH.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()
    engine = create_engine(f"sqlite:///{tmp_db}", future=True)
    schemas.Base.metadata.drop_all(engine)
    schemas.Base.metadata.create_all(engine)
    # Idempotent column migrations for legacy DBs (CREATE TABLE IF NOT EXISTS
    # doesn't add columns to an existing table; ALTER TABLE fills the gap).
    with engine.begin() as conn:
        for table, col, ddl in schemas.ORM_COLUMN_MIGRATIONS:
            existing = {row[1] for row in conn.exec_driver_sql(
                f"PRAGMA table_info({table})").fetchall()}
            if col not in existing:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
                log.info("Migrated: %s.%s (%s)", table, col, ddl)

    # Phase 5 / Phase 6 / Phase 7：补建回测、赔率、Provider、增强数据
    # 相关表。这些表不属于 scripts/schemas.py 定义的 ORM Base，
    # 因此用 ensure_tables 显式创建（IF NOT EXISTS），避免破坏
    # 已有数据。
    # NOTE (Windows fix): enrichment_storage / plan_service open DB_PATH via
    # sqlite3 directly (not via the `engine` arg).  To prevent them from
    # locking the *real* DB file — which would block the atomic rename at the
    # end — we pass `tmp_db` explicitly to functions that support it, and
    # temporarily monkey-patch app.core.config for those that don't.
    try:
        from app.backtesting import backtest_storage
        from app.odds import odds_storage
        from app.enrichment import enrichment_storage
        from app.user import user_storage
        from app.billing import plan_service
        from app.core import config as _app_config
        backtest_storage.ensure_tables(engine)
        odds_storage.ensure_tables(engine)
        # Pass tmp_db so enrichment tables go into the tmp file, not the real DB.
        enrichment_storage.ensure_tables(tmp_db)
        # 第八阶段：用户 / 计费 / 历史
        user_storage.ensure_tables(engine)
        # seed_plans also opens DB_PATH directly; patch app config temporarily.
        _orig_cfg_path = _app_config.DB_PATH
        _app_config.DB_PATH = tmp_db
        try:
            plan_service.seed_plans()
        finally:
            _app_config.DB_PATH = _orig_cfg_path
    except Exception as exc:  # noqa: BLE001
        log.warning("ensure phase5/6/7/8 tables failed: %s", exc)


    SessionLocal = sessionmaker(bind=engine, future=True)
    stats: dict[str, Any] = {
        "matches_inserted": 0,
        "coverage_logs": 0,
        "db_path": str(config.DB_PATH),
        "db_size_bytes": 0,
    }

    with SessionLocal() as session:
        try:
            stats["matches_inserted"] = _insert_matches(session, df)
        except Exception as exc:  # noqa: BLE001
            log.exception("Insert matches failed: %s", exc)
            session.rollback()

        wc_summary = io_utils.load_summary(config.WORLDCUP_SUMMARY_JSON)
        lg_summary = io_utils.load_summary(config.LEAGUE_SUMMARY_JSON)
        try:
            stats["coverage_logs"] = (
                _write_coverage_logs(session, wc_summary, "openfootball")
                + _write_coverage_logs(session, lg_summary, "football-data.co.uk")
            )
        except Exception as exc:  # noqa: BLE001
            log.exception("Coverage log insert failed: %s", exc)
            session.rollback()

    # Windows-safe DB finalisation.
    # Strategy:
    #   1. Checkpoint + switch WAL → DELETE journal so all WAL handles are closed.
    #   2. Dispose every SQLAlchemy engine in the process.
    #   3. Force GC + brief sleep so OS releases file handles.
    #   4. Copy tmp → DB_PATH with shutil.copy2 (copy doesn't require moving
    #      the source, avoiding WinError 32 when WAL files are momentarily busy).
    #   5. Delete the tmp file.
    import gc
    import shutil
    import time

    # Step 1: flush WAL and switch to DELETE journal (closes WAL file handles).
    try:
        with engine.connect() as _wconn:
            _wconn.exec_driver_sql("PRAGMA wal_checkpoint(TRUNCATE)")
            _wconn.exec_driver_sql("PRAGMA journal_mode=DELETE")
    except Exception as _wexc:  # noqa: BLE001
        log.warning("WAL checkpoint/journal reset failed (non-fatal): %s", _wexc)

    # Step 2: dispose all engines.
    engine.dispose()
    try:
        from app.db import database as _app_db  # type: ignore  # noqa: E402
        if getattr(_app_db, "engine", None) is not None:
            _app_db.engine.dispose()
    except Exception:  # noqa: BLE001
        pass
    try:
        from sqlalchemy import engine as _sa_engine_mod  # type: ignore  # noqa: E402
        for _eng in list(getattr(_sa_engine_mod, "_engine_registry", [])):
            try:
                _eng.dispose()
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass

    # Step 3: GC + sleep.
    gc.collect()
    time.sleep(1.5)

    # Step 4 & 5: copy then unlink (avoids rename lock on Windows).
    last_err: Exception | None = None
    for attempt in range(8):
        try:
            shutil.copy2(str(tmp_db), str(config.DB_PATH))
            last_err = None
            break
        except (PermissionError, OSError) as exc:  # noqa: PERF203
            last_err = exc
            log.warning("copy attempt %d failed: %s; sleeping 2s", attempt + 1, exc)
            gc.collect()
            time.sleep(2.0)
    if last_err is not None:
        raise last_err
    # Clean up tmp.
    try:
        tmp_db.unlink(missing_ok=True)
        for _suf in ("-wal", "-shm"):
            _p = tmp_db.with_name(tmp_db.name + _suf)
            _p.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    stats["db_size_bytes"] = config.DB_PATH.stat().st_size
    log.info(
        "build_database done: matches=%s coverage_logs=%s db=%s (%.1f KB)",
        stats["matches_inserted"], stats["coverage_logs"],
        config.DB_PATH, stats["db_size_bytes"] / 1024,
    )
    return stats


if __name__ == "__main__":
    main()
