r"""Fetch World Cup data from a local checkout of openfootball/worldcup.

This is an alternative to `fetch_worldcup_data.py` (which uses the
remote openfootball/worldcup.json per-year URLs). The local source is
preferred when the user has already cloned the repo (e.g.
`F:\Web\足球量化AI\历届世界杯数据\worldcup`) and we want to read from
disk instead of hitting GitHub.

Inputs
------
- The `openfootball/worldcup` repo layout:
    <root>/<year>--<host>/
        cup.txt          (always)
        cup_finals.txt   (1986+)
        cup_stadiums.csv (2014+)

Output
------
- `data/processed/worldcup_matches.csv`
- `data/processed/_fetch_worldcup_summary.json`

Configuration via environment
------------------------------
- `WORLDCUP_LOCAL_DIR` -- path to the local repo root. Default:
  `F:/Web/足球量化AI/历届世界杯数据/worldcup` (the path the user provided).

We never fabricate data; missing scores stay NaN and the row is marked
`data_quality = scheduled_no_result`.
"""
from __future__ import annotations

import logging
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils, schemas, worldcup_local  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, schemas, worldcup_local  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("fetch_worldcup_local")


DEFAULT_LOCAL_DIR = r"F:\Web\足球量化AI\历届世界杯数据\worldcup"


def _resolve_local_dir() -> Path:
    """Return the configured (or default) local source root."""
    p = os.environ.get("WORLDCUP_LOCAL_DIR", DEFAULT_LOCAL_DIR)
    path = Path(p)
    if not path.exists():
        log.error("Local worldcup dir does not exist: %s", path)
    return path


def main() -> dict[str, Any]:
    log.info("=== fetch_worldcup_local starting ===")
    local_dir = _resolve_local_dir()
    io_utils.ensure_dir(config.RAW_WORLDCUP_DIR)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    summary: dict[str, Any] = {
        "source": "openfootball_worldcup_repo",
        "local_dir": str(local_dir),
        "fetched_years": [],
        "missing_years": [],
        "failed_years": [],
        "scheduled_years": [],
        "total_rows": 0,
        "field_coverage": {},
        "errors": [],
        "per_year": [],
    }

    if not local_dir.exists():
        summary["errors"].append(f"local_dir missing: {local_dir}")
        log.error("local_dir missing: %s", local_dir)
        # Write an empty CSV so downstream steps can still find it.
        df = pd.DataFrame(columns=schemas.WORLDCUP_SCHEMA)
        io_utils.write_csv_atomic(df, config.WORLDCUP_CSV)
        io_utils.save_summary(config.WORLDCUP_SUMMARY_JSON, summary)
        return summary

    years_available = worldcup_local.discover_years(local_dir)
    log.info("Local years discovered: %s", years_available)

    all_rows: list[dict[str, Any]] = []

    try:
        for year in years_available:
            year_dir = next(
                (d for d in local_dir.iterdir()
                 if d.is_dir() and d.name.startswith(f"{year}--")),
                None,
            )
            if year_dir is None:
                summary["missing_years"].append(year)
                continue
            try:
                rows = worldcup_local.load_year(year_dir)
            except Exception as exc:  # noqa: BLE001
                summary["failed_years"].append({"year": year, "error": str(exc)})
                log.exception("Failed to load year %s: %s", year, exc)
                continue

            if not rows:
                summary["missing_years"].append(year)
                log.warning("No matches parsed for year %s", year)
                continue

            # Best-effort: copy raw files to data/raw/worldcup/ for
            # traceability.
            try:
                dest = config.RAW_WORLDCUP_DIR / f"{year}--{year_dir.name.split('--', 1)[1]}"
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(year_dir, dest)
            except Exception as exc:  # noqa: BLE001
                log.debug("Could not copy raw for %s: %s", year, exc)

            all_rows.extend(rows)
            summary["fetched_years"].append(year)
            summary["per_year"].append({
                "year": year,
                "status": "ok",
                "rows": len(rows),
                "source_dir": str(year_dir),
                "error": None,
            })
            qualities = {r.get("data_quality") for r in rows}
            if qualities == {"scheduled_no_result"}:
                summary["scheduled_years"].append(year)
            log.info("Year %s: %s rows (qualities=%s)", year, len(rows), qualities)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"main loop crashed: {exc}")
        log.exception("fetch_worldcup_local main loop crashed: %s", exc)

    if all_rows:
        df = pd.DataFrame(all_rows, columns=schemas.WORLDCUP_SCHEMA)
    else:
        df = pd.DataFrame(columns=schemas.WORLDCUP_SCHEMA)
    summary["total_rows"] = len(df)

    coverage: dict[str, dict[str, Any]] = {}
    if len(df) > 0:
        for col in df.columns:
            n_missing = int(df[col].isna().sum())
            coverage[col] = {
                "missing_count": n_missing,
                "missing_rate": round(n_missing / len(df) * 100, 2),
            }
    summary["field_coverage"] = coverage

    try:
        io_utils.write_csv_atomic(df, config.WORLDCUP_CSV)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"write_csv failed: {exc}")
        log.error("write worldcup_matches.csv failed: %s", exc)

    try:
        io_utils.save_summary(config.WORLDCUP_SUMMARY_JSON, summary)
    except Exception as exc:  # noqa: BLE001
        log.error("write worldcup summary failed: %s", exc)

    log.info(
        "fetch_worldcup_local done: rows=%s, fetched=%s, missing=%s, failed=%s, scheduled=%s",
        summary["total_rows"],
        len(summary["fetched_years"]),
        len(summary["missing_years"]),
        len(summary["failed_years"]),
        len(summary["scheduled_years"]),
    )
    return summary


if __name__ == "__main__":
    main()
