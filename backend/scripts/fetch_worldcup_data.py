"""Fetch World Cup data from OpenFootball's public per-year JSON.

Workflow
--------
1. For each year in `config.WORLDCUP_YEARS`, try the per-year URL
   `https://raw.githubusercontent.com/openfootball/worldcup.json/master/{year}/worldcup.json`.
2. The JSON shape is flat:

       {
         "name": "World Cup 2018",
         "matches": [
           {"round": "Matchday 1", "date": "2018-06-14", "time": "18:00 UTC+3",
            "team1": "Russia", "team2": "Saudi Arabia",
            "score": {"ft": [5, 0], "ht": [2, 0]},
            "goals1": [...], "goals2": [...],
            "group": "Group A", "ground": "Luzhniki Stadium, Moscow"},
           ...
         ]
       }

   Some 2026 matches have no `score` field (matches not yet played).
   Those are kept with NaN scores and `data_quality = scheduled_no_result`.

3. We NEVER fabricate scores, odds, xG, or any other field.

4. The 2025 directory exists in the repo but contains no `worldcup.json`
   (it's a stub). The script tolerates a 404 on any given year and
   records it as `missing` in the sidecar summary.

Robustness
----------
- Each year download is wrapped in retry + try/except. A failed year is
  logged as WARNING and the loop continues.
- The main body is wrapped in a broad try/except so the script never
  crashes the rest of the pipeline.
- A sidecar `_fetch_worldcup_summary.json` is written so
  `build_database.py` and `generate_coverage_report.py` can report
  per-year status without re-running the fetcher.
"""
from __future__ import annotations

import json
import logging
import os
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
    from scripts import config, http_client, io_utils, schemas  # type: ignore  # noqa: E402
else:
    from . import config, http_client, io_utils, schemas  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("fetch_worldcup_data")


# ---------------------------------------------------------------------------
# Field extraction
# ---------------------------------------------------------------------------
def _coerce_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        if np.isnan(v):
            return None
        return int(v)
    if isinstance(v, str) and v.strip() != "":
        try:
            return int(v)
        except ValueError:
            return None
    return None


def _derive_ftr(home: Optional[int], away: Optional[int]) -> str:
    if home is None or away is None:
        return ""
    if home > away:
        return "H"
    if home < away:
        return "A"
    return "D"


def _parse_ground(ground: Any) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """The `ground` field is a free-text string like 'Luzhniki Stadium, Moscow'.

    Returns (stadium, city, country). Country is left None because the
    free-text rarely contains it; we fill it from the year -> host
    country table below.
    """
    if not isinstance(ground, str) or not ground.strip():
        return None, None, None
    parts = [p.strip() for p in ground.split(",")]
    stadium = parts[0] if parts else None
    city = parts[1] if len(parts) >= 2 else None
    # Country is intentionally left None from this string (host country
    # is added separately via YEAR_HOST_COUNTRY).
    return stadium, city, None


# Host country per World Cup year (used to populate the `country` column).
YEAR_HOST_COUNTRY: dict[int, str] = {
    1930: "Uruguay", 1934: "Italy", 1938: "France", 1950: "Brazil",
    1954: "Switzerland", 1958: "Sweden", 1962: "Chile", 1966: "England",
    1970: "Mexico", 1974: "West Germany", 1978: "Argentina", 1982: "Spain",
    1986: "Mexico", 1990: "Italy", 1994: "United States", 1998: "France",
    2002: "Japan/South Korea", 2006: "Germany", 2010: "South Africa",
    2014: "Brazil", 2018: "Russia", 2022: "Qatar", 2026: "USA/Canada/Mexico",
}


def _parse_match(match: dict[str, Any], tournament_year: int) -> Optional[dict[str, Any]]:
    try:
        home_name = match.get("team1")
        away_name = match.get("team2")
        if not isinstance(home_name, str) or not isinstance(away_name, str):
            return None
        if not home_name.strip() or not away_name.strip():
            return None

        date_str = match.get("date")
        if not isinstance(date_str, str) or not date_str.strip():
            return None

        score = match.get("score")
        home_score: Optional[int] = None
        away_score: Optional[int] = None
        if isinstance(score, dict):
            ft = score.get("ft")
            if isinstance(ft, (list, tuple)) and len(ft) == 2:
                home_score = _coerce_int(ft[0])
                away_score = _coerce_int(ft[1])

        stadium, city, _ = _parse_ground(match.get("ground"))
        country = YEAR_HOST_COUNTRY.get(tournament_year)

        has_result = home_score is not None and away_score is not None
        has_stadium = bool(stadium)
        if not has_result:
            quality = "scheduled_no_result"
        elif has_stadium:
            quality = "complete"
        else:
            quality = "partial"

        round_name = match.get("group") or match.get("round") or ""

        return {
            "competition": "World Cup",
            "season": str(tournament_year),
            "tournament_year": tournament_year,
            "round": round_name,
            "date": date_str,
            "home_team": home_name.strip(),
            "away_team": away_name.strip(),
            "home_score": home_score,
            "away_score": away_score,
            "full_time_result": _derive_ftr(home_score, away_score),
            "home_xg": np.nan,
            "away_xg": np.nan,
            "home_odds": np.nan,
            "draw_odds": np.nan,
            "away_odds": np.nan,
            "stadium": stadium,
            "city": city,
            "country": country,
            "source": "openfootball",
            "data_quality": quality,
            "created_at": io_utils.now_iso(),
        }
    except Exception as exc:  # noqa: BLE001
        log.warning("Skipping malformed match in %s: %s", tournament_year, exc)
        return None


# ---------------------------------------------------------------------------
# Per-year download + parse
# ---------------------------------------------------------------------------
def _year_url(year: int) -> str:
    return f"https://raw.githubusercontent.com/openfootball/worldcup.json/master/{year}/worldcup.json"


def _fetch_year(year: int) -> dict[str, Any]:
    """Fetch and parse one year. Returns a record dict (no DataFrame)."""
    url = _year_url(year)
    record: dict[str, Any] = {
        "year": year,
        "url": url,
        "status": "missing",
        "rows": 0,
        "error": None,
        "raw_path": None,
        "rows_kept": [],
    }

    ok, content, status, err = http_client.safe_get(url)
    if not ok or content is None:
        if status == 404:
            record["status"] = "missing"
            record["error"] = "404"
        else:
            record["status"] = "failed"
            record["error"] = str(err)
        log.warning("World Cup %s fetch failed: %s", year, record["error"])
        return record

    # Save raw payload (even if parsing later fails - it's our evidence).
    raw_path = config.RAW_WORLDCUP_DIR / f"{year}.json"
    try:
        io_utils.write_bytes_atomic(content, raw_path)
        record["raw_path"] = str(raw_path)
    except Exception as exc:  # noqa: BLE001
        log.debug("Could not save raw for %s: %s", year, exc)

    try:
        payload = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        record["status"] = "failed"
        record["error"] = f"json_decode_error: {exc}"
        log.warning("World Cup %s JSON decode failed: %s", year, exc)
        return record

    matches = payload.get("matches")
    if not isinstance(matches, list):
        record["status"] = "failed"
        record["error"] = "no_matches_array"
        log.warning("World Cup %s: no 'matches' array in payload", year)
        return record

    parsed: list[dict[str, Any]] = []
    for m in matches:
        row = _parse_match(m, year)
        if row is not None:
            parsed.append(row)

    if not parsed:
        record["status"] = "missing"
        record["error"] = "no_parsable_matches"
        log.warning("World Cup %s: 0 matches parsed", year)
        return record

    record["status"] = "ok"
    record["rows"] = len(parsed)
    record["rows_kept"] = parsed
    log.info("World Cup %s: %s matches parsed", year, len(parsed))
    return record


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> dict[str, Any]:
    log.info("=== fetch_worldcup_data starting ===")
    io_utils.ensure_dir(config.RAW_WORLDCUP_DIR)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    summary: dict[str, Any] = {
        "source": "openfootball",
        "url_pattern": "https://raw.githubusercontent.com/openfootball/worldcup.json/master/{year}/worldcup.json",
        "fetched_years": [],
        "missing_years": [],
        "failed_years": [],
        "scheduled_years": [],
        "total_rows": 0,
        "field_coverage": {},
        "errors": [],
        "per_year": [],
    }

    all_rows: list[dict[str, Any]] = []

    try:
        for year in config.WORLDCUP_YEARS:
            rec = _fetch_year(year)
            summary["per_year"].append({
                "year": rec["year"],
                "status": rec["status"],
                "rows": rec["rows"],
                "url": rec["url"],
                "error": rec["error"],
            })
            if rec["status"] == "ok":
                summary["fetched_years"].append(year)
                all_rows.extend(rec["rows_kept"])
                # Scheduled = ok but every row has data_quality == scheduled_no_result
                if all(r["data_quality"] == "scheduled_no_result" for r in rec["rows_kept"]):
                    summary["scheduled_years"].append(year)
            elif rec["status"] == "failed":
                summary["failed_years"].append({"year": year, "error": rec["error"]})
            else:  # missing
                summary["missing_years"].append(year)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"main loop crashed: {exc}")
        log.exception("fetch_worldcup_data main loop crashed: %s", exc)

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
        "fetch_worldcup_data done: rows=%s, fetched=%s, missing=%s, failed=%s, scheduled=%s",
        summary["total_rows"],
        len(summary["fetched_years"]),
        len(summary["missing_years"]),
        len(summary["failed_years"]),
        len(summary["scheduled_years"]),
    )
    return summary


if __name__ == "__main__":
    main()
