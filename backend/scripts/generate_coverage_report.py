"""Generate data/processed/data_coverage_report.md.

Reads:
  - data/processed/all_matches.csv
  - data/processed/_fetch_worldcup_summary.json
  - data/processed/_fetch_league_summary.json

Writes a single Markdown file with:
  1. World Cup coverage (per year, status, source, quality)
  2. Five major leagues coverage (per league-season)
  3. Field-level missing-rate matrix
  4. Data-quality tier counts
  5. Source citations & licences
  6. Known limitations
"""
from __future__ import annotations

import logging
import sys
from collections import Counter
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
    from scripts import config, io_utils  # type: ignore  # noqa: E402
else:
    from . import config, io_utils  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("generate_coverage_report")


# Field -> (description, source_coverage). Used in the matrix table.
FIELD_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "home_score": ("Full-time home goals", "football-data.co.uk, openfootball"),
    "away_score": ("Full-time away goals", "football-data.co.uk, openfootball"),
    "full_time_result": ("H / D / A", "football-data.co.uk, openfootball (derived)"),
    "half_time_home_score": ("Half-time home goals", "football-data.co.uk"),
    "half_time_away_score": ("Half-time away goals", "football-data.co.uk"),
    "half_time_result": ("H / D / A", "football-data.co.uk"),
    "home_shots": ("Total shots", "football-data.co.uk"),
    "away_shots": ("Total shots", "football-data.co.uk"),
    "home_shots_on_target": ("Shots on target", "football-data.co.uk"),
    "away_shots_on_target": ("Shots on target", "football-data.co.uk"),
    "home_corners": ("Corners won", "football-data.co.uk"),
    "away_corners": ("Corners won", "football-data.co.uk"),
    "home_fouls": ("Fouls committed", "football-data.co.uk"),
    "away_fouls": ("Fouls committed", "football-data.co.uk"),
    "home_yellow_cards": ("Yellow cards", "football-data.co.uk"),
    "away_yellow_cards": ("Yellow cards", "football-data.co.uk"),
    "home_red_cards": ("Red cards", "football-data.co.uk"),
    "away_red_cards": ("Red cards", "football-data.co.uk"),
    "home_xg": ("Expected goals", "football-data.co.uk (recent seasons only)"),
    "away_xg": ("Expected goals", "football-data.co.uk (recent seasons only)"),
    "home_odds": ("Home win odds", "football-data.co.uk (priority chain)"),
    "draw_odds": ("Draw odds", "football-data.co.uk (priority chain)"),
    "away_odds": ("Away win odds", "football-data.co.uk (priority chain)"),
    "stadium": ("Stadium name", "openfootball (worldcup only)"),
    "city": ("City", "openfootball (worldcup only)"),
    "country": ("Country", "openfootball + competition table"),
    "tournament_year": ("World Cup year", "openfootball"),
    "league_code": ("Football-data league code", "football-data.co.uk"),
    "round": ("Round / matchday label", "openfootball + football-data.co.uk"),
}


def _wc_table(summary: dict[str, Any]) -> str:
    fetched = set(summary.get("fetched_years") or [])
    missing = set(summary.get("missing_years") or [])
    failed = {f.get("year") if isinstance(f, dict) else f for f in (summary.get("failed_years") or [])}
    scheduled = set(summary.get("scheduled_years") or [])

    rows = []
    for year in sorted(set(fetched | missing | failed | set(config.WORLDCUP_YEARS))):
        if year in missing:
            status = "missing"
            source = "-"
        elif year in failed:
            status = "failed"
            source = "-"
        elif year in scheduled:
            status = "ok (scheduled, no results)"
            source = "openfootball"
        elif year in fetched:
            status = "ok"
            source = "openfootball"
        else:
            status = "missing"
            source = "-"
        rows.append((year, status, source))
    lines = [
        "| Year | Status | Source |",
        "|------|--------|--------|",
    ]
    for year, status, source in rows:
        lines.append(f"| {year} | {status} | {source} |")
    return "\n".join(lines)


def _league_table(summary: dict[str, Any]) -> str:
    blocks: list[str] = []
    leagues = (summary.get("leagues") or {})
    for code in config.LEAGUE_CODES:
        lg = leagues.get(code) or {}
        lines = [
            f"### {lg.get('competition', code)} ({code})",
            f"- Country: {lg.get('country', '-')}",
            f"- Seasons fetched: **{lg.get('ok_count', 0)}**",
            f"- Seasons missing: **{lg.get('missing_count', 0)}**",
            f"- Seasons failed: **{lg.get('failed_count', 0)}**",
            f"- Total rows: **{lg.get('rows', 0)}**",
            "",
            "| Season | Status | URL | Rows |",
            "|--------|--------|-----|------|",
        ]
        for s in lg.get("seasons", []):
            status = s.get("status", "missing")
            url = (s.get("url") or "-").replace("|", "/")
            rows = s.get("rows", 0) if status == "ok" else "-"
            lines.append(f"| {s.get('season','-')} | {status} | {url} | {rows} |")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _field_matrix(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "_No match rows available._"
    total = len(df)
    lines = [
        "| Field | Missing rate | Present | Source | Notes |",
        "|-------|-------------:|--------:|--------|-------|",
    ]
    # Iterate over the unified schema for stability.
    for col in schemas_list():
        if col not in df.columns:
            continue
        n_missing = int(df[col].isna().sum())
        rate = round(n_missing / total * 100, 2) if total else 0.0
        present = total - n_missing
        desc, source = FIELD_DESCRIPTIONS.get(col, ("-", "-"))
        lines.append(f"| {col} | {rate:.2f}% | {present} | {source} | {desc} |")
    return "\n".join(lines)


def schemas_list() -> list[str]:
    if __package__ in (None, ""):
        from scripts import schemas  # type: ignore
    else:
        from . import schemas
    return list(schemas.STANDARD_MATCH_SCHEMA)


def _quality_counts(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "_No data._"
    counts = Counter(df.get("data_quality", pd.Series(dtype=object)).fillna("unknown").tolist())
    total = sum(counts.values())
    lines = [
        "| Quality tier | Count | Share |",
        "|--------------|------:|------:|",
    ]
    for k, v in counts.most_common():
        share = round(v / total * 100, 2) if total else 0.0
        lines.append(f"| {k} | {v} | {share:.2f}% |")
    return "\n".join(lines)


def _db_counts() -> dict[str, int]:
    counts = {"injuries": 0, "lineups": 0, "xg_stats": 0, "live_odds": 0}
    db_path = config.DB_PATH
    if db_path.exists():
        import sqlite3
        try:
            with sqlite3.connect(db_path) as conn:
                c = conn.cursor()
                for table in counts:
                    # check if table exists in sqlite_master first to avoid OperationalError
                    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
                    if c.fetchone():
                        c.execute(f"SELECT COUNT(*) FROM {table}")
                        counts[table] = c.fetchone()[0]
        except Exception as e:
            log.error("Failed to query SQLite DB for counts: %s", e)
    return counts


def main() -> dict[str, Any]:
    log.info("=== generate_coverage_report starting ===")
    io_utils.ensure_dir(config.PROCESSED_DIR)

    df = io_utils.read_csv_robust(config.ALL_MATCHES_CSV)
    if df is None or df.empty:
        log.warning("all_matches.csv is empty; report will reflect zero coverage")
        df = pd.DataFrame()

    wc_summary = io_utils.load_summary(config.WORLDCUP_SUMMARY_JSON) or {}
    lg_summary = io_utils.load_summary(config.LEAGUE_SUMMARY_JSON) or {}

    total_rows = len(df) if df is not None else 0
    db_info = _db_counts()
    header = f"""# Football Quant AI — Data Coverage Report

Generated at: {io_utils.now_iso()}

This report is auto-generated from the most recent run of the data
pipeline. It describes what data was successfully fetched, what was
missing, and which fields are sparse. The pipeline NEVER fabricates
values: every empty cell below corresponds to a field that the public
source did not provide.

**Disclaimer:** this project does not constitute betting advice. Any
downstream use for wagering is at the user's own risk.

## 0. Pipeline summary

- Total rows in `all_matches.csv`: **{total_rows}**
- World Cup rows: **{wc_summary.get('total_rows', 0)}**
- League rows: **{lg_summary.get('totals', {}).get('rows', 0)}**
- World Cup years fetched: **{len(wc_summary.get('fetched_years', []))}**
- League seasons fetched: **{lg_summary.get('totals', {}).get('seasons_ok', 0)}**
- League seasons missing: **{lg_summary.get('totals', {}).get('seasons_missing', 0)}**
- League seasons failed: **{lg_summary.get('totals', {}).get('seasons_failed', 0)}**
"""

    section_wc = f"""## 1. World Cup coverage

Source: `openfootball/worldcup.json` (CC BY-SA 3.0)

- Years in scope: {config.WORLDCUP_YEARS}
- Fetched: {wc_summary.get('fetched_years', [])}
- Missing: {wc_summary.get('missing_years', [])}
- Failed: {wc_summary.get('failed_years', [])}
- Scheduled (no results yet): {wc_summary.get('scheduled_years', [])}

{_wc_table(wc_summary)}
"""

    section_leagues = f"""## 2. Five major leagues coverage

Source: `football-data.co.uk`

{_league_table(lg_summary)}
"""

    section_fields = f"""## 3. Field-level coverage (all matches)

The table below counts NaN values across `all_matches.csv`. Fields not
provided by a public source stay empty — they are NOT silently filled.

{_field_matrix(df)}
"""

    section_enhanced = f"""## 3b. Enhanced data (Phase 7 / Phase 8)

Enhanced player-level and pre-match data has been integrated from SofaScore and Transfermarkt:

- Injuries and Suspensions (Transfermarkt): **{db_info['injuries']}** rows
- Starting Lineups and Tactics (SofaScore): **{db_info['lineups']}** rows
- Match xG Stats (Statsbomb/Understat): **{db_info['xg_stats']}** rows
- Live Odds (Pinnacle/Bet365): **{db_info['live_odds']}** rows
"""

    section_quality = f"""## 4. Data quality tier counts

{_quality_counts(df)}
"""

    section_sources = """## 5. Source citations

- World Cup: <https://github.com/openfootball/worldcup.json> (CC BY-SA 3.0)
- Five major leagues: <https://www.football-data.co.uk/> (free for
  non-commercial use; per-season CSVs contain scores, shots, corners,
  cards, and bookmaker odds)

These two sources are the only ones used in Phase 1. All values in the
final CSVs and SQLite database originate from one of them (or are
recorded as missing in the coverage matrix).
"""

    section_limits = """## 6. Known limitations

- The OpenFootball JSON has no xG, no betting odds, and (for older
  tournaments) sometimes incomplete stadium metadata. Those fields stay
  as NaN.
- The 2026 World Cup begins on 2026-06-11; rows in that edition will
  have empty scores and `data_quality = scheduled_no_result` until the
  source updates the JSON.
- football-data.co.uk coverage for the Big 5 starts around 1993/94.
  Earlier seasons are simply missing — they are not approximated.
- Earlier league seasons (1990s) often have no shot / corner /
  foul / cards columns. Missing columns map to NaN per-row.
- xG from football-data.co.uk only exists in the most recent seasons
  (post-2020); historical xG requires an Understat or paid provider.
- Tactical lineups and pre-match injuries: now covered via Sofascore and Transfermarkt enhanced data feeds.
"""

    body = "\n".join([
        header, section_wc, section_leagues, section_fields, section_enhanced,
        section_quality, section_sources, section_limits,
    ])

    target = config.COVERAGE_REPORT_MD
    target.write_text(body, encoding="utf-8")
    log.info("Wrote coverage report: %s (%d bytes)", target, target.stat().st_size)
    return {"path": str(target), "rows": total_rows}


if __name__ == "__main__":
    main()
