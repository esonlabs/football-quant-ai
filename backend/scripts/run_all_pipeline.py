"""One-command orchestrator for the entire Phase 1 data pipeline.

Usage:
    python backend/scripts/run_all_pipeline.py
    python backend/scripts/run_all_pipeline.py --skip-fetch
    python backend/scripts/run_all_pipeline.py --only fetch_worldcup_data
    python backend/scripts/run_all_pipeline.py --only clean_data,build_database

Steps (in order):
    1. Bootstrap directory structure
    2. fetch_worldcup_data.py
    3. fetch_league_data.py
    4. clean_data.py
    5. build_database.py
    6. generate_coverage_report.py
    7. Print summary
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

_SCRIPT_DIR = Path(__file__).resolve().parent
# Support both `python scripts/run_all_pipeline.py` (no package context)
# and `python -m scripts.run_all_pipeline` (package context).
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))
if "." in str(_SCRIPT_DIR.name) and __package__:
    from . import config, io_utils
else:
    from scripts import config, io_utils  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("run_all_pipeline")

PIPELINE_STEPS: list[tuple[str, str]] = [
    ("fetch_worldcup_local",      "Fetch World Cup history from local openfootball repo (1930-2022 + 2026 schedule)"),
    ("fetch_worldcup_2026_local", "Overlay 2026 World Cup with structured JSON data (groups, stadiums)"),
    ("fetch_worldcup_2026_wiki",  "Overlay 2026 World Cup group stage with Wikipedia match details"),
    ("fetch_league_data",         "Fetch five major leagues from football-data.co.uk"),
    ("fetch_soccerdata",          "Fetch extended stats via soccerdata (FBref xG, ClubElo; Transfermarkt opt-in)"),
    ("clean_data",                "Clean, unify, and de-duplicate"),
    ("build_database",            "Build SQLite database"),
    ("generate_coverage_report",  "Generate data coverage report"),
]


def bootstrap_dirs() -> None:
    log.info("Bootstrapping directory structure ...")
    for d in [
        config.RAW_WORLDCUP_DIR,
        config.RAW_LEAGUE_DIR,
        config.PROCESSED_DIR,
        config.DATA_DIR,
    ]:
        io_utils.ensure_dir(d)


def _run_step(script: str) -> tuple[str, float, str]:
    """Run a single script as a subprocess; return (status, duration, error)."""
    script_path = _SCRIPT_DIR / f"{script}.py"
    t0 = time.time()
    log.info("=== Running %s ===", script)
    env = os.environ.copy()
    # Inherit LOG_LEVEL for children.
    env.setdefault("LOG_LEVEL", config.LOG_LEVEL)
    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            env=env,
            cwd=str(_SCRIPT_DIR),
            check=False,
        )
        duration = time.time() - t0
        if result.returncode == 0:
            log.info("Step %s OK (%.1fs)", script, duration)
            return "ok", duration, ""
        else:
            log.error("Step %s FAILED with exit code %s (%.1fs)", script, result.returncode, duration)
            return "failed", duration, f"exit_code={result.returncode}"
    except Exception as exc:  # noqa: BLE001
        duration = time.time() - t0
        log.exception("Step %s crashed: %s", script, exc)
        return "failed", duration, str(exc)


def _print_summary(results: list[tuple[str, str, float, str]]) -> None:
    print("\n" + "=" * 60)
    print("Football Quant AI - pipeline run summary")
    print("=" * 60)
    for script, status, duration, err in results:
        marker = "OK  " if status == "ok" else "FAIL"
        print(f"  [{marker}] {script:<30s} {duration:>6.1f}s")
        if err:
            print(f"         reason: {err}")
    total = sum(d for _, _, d, _ in results)
    print(f"Total wall-clock: {total:.1f}s")

    outputs = [
        config.WORLDCUP_CSV,
        config.LEAGUE_CSV,
        config.ALL_MATCHES_CSV,
        config.DB_PATH,
        config.COVERAGE_REPORT_MD,
    ]
    print("\nOutputs:")
    for p in outputs:
        if p.exists():
            size = p.stat().st_size
            print(f"  [OK]   {p} ({size:,} bytes)")
        else:
            print(f"  [MISS] {p}")
    print("=" * 60)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Football Quant AI data pipeline.")
    parser.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Skip the two fetchers and rebuild from existing processed CSVs.",
    )
    parser.add_argument(
        "--only",
        default=None,
        help="Comma-separated list of step names to run (e.g. clean_data,build_database). Default: all.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    bootstrap_dirs()

    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        steps = [(name, desc) for name, desc in PIPELINE_STEPS if name in wanted]
    else:
        steps = list(PIPELINE_STEPS)

    if args.skip_fetch:
        steps = [(n, d) for n, d in steps if "fetch" not in n]

    if not steps:
        log.error("No steps to run (check --only / --skip-fetch)")
        return 1

    log.info("Pipeline will run: %s", [n for n, _ in steps])

    results: list[tuple[str, str, float, str]] = []
    for name, _desc in steps:
        status, duration, err = _run_step(name)
        results.append((name, status, duration, err))

    _print_summary(results)

    # Pipeline "succeeds" if at least the clean + build + report steps
    # succeeded. Fetch failures are tolerated (they show in coverage).
    fatal = {n for n, st, _, _ in results if st == "failed" and n in ("clean_data", "build_database", "generate_coverage_report")}
    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main())
