r"""Fetch supplementary 2026 World Cup data from a local JSON dump.

This source is the `worldcup2026` project — a Node/Express MongoDB seed
with separate JSON files for matches, teams, stadiums, and group
standings. It's complementary to the openfootball/worldcup local repo
(used by `fetch_worldcup_local.py`): the openfootball data is text-based
and may be incomplete for 2026, while this JSON dump is structured and
has explicit group/matchday fields.

Layout expected
---------------
    <root>/
        football.matches.json      # list of 104 matches
        football.teams.json        # list of 48 teams
        football.stadiums.json     # list of 16 stadiums
        football.matchtables.json  # list of 12 group standings

Match data fields:
    id, home_team_id, away_team_id, home_score, away_score,
    home_scorers, away_scorers, group, matchday, local_date,
    persian_date, stadium_id, finished, time_elapsed, type

Behaviour
---------
- Read every match, look up the team/stadium by id, and build rows in
  the standard `WORLDCUP_SCHEMA`.
- `finished` field is "TRUE" or "FALSE". When "FALSE" the row is
  marked `data_quality = scheduled_no_result` and scores are NaN. We
  NEVER fabricate results.
- We OVERWRITE rows for `tournament_year = 2026` only — the historical
  years (1930–2022) remain in the CSV; we don't touch them.
- The final CSV contains the union of historical + 2026.

Configuration
-------------
- `WORLDCUP_2026_LOCAL_DIR` -- path to the `worldcup2026` folder.
  Default: `F:\Web\足球量化AI\2026世界杯数据\worldcup2026`.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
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
    from scripts import config, io_utils, schemas  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, schemas  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("fetch_worldcup_2026_local")


DEFAULT_2026_DIR = r"F:\Web\足球量化AI\2026世界杯数据\worldcup2026"


# ---------------------------------------------------------------------------
# Round label inference (group + matchday -> friendly round name)
# ---------------------------------------------------------------------------
def _round_label(group: Optional[str], matchday: Optional[str], mtype: Optional[str]) -> str:
    """Translate group/matchday/type into a round label like 'Group A' or 'Round of 32'."""
    mt = (mtype or "").lower().strip()
    KNOCKOUT = {
        "r32": "Round of 32",
        "r16": "Round of 16",
        "qf":  "Quarter-finals",
        "sf":  "Semi-finals",
        "third": "Third-place Playoff",
        "final": "Final",
    }
    if mt in KNOCKOUT:
        return KNOCKOUT[mt]
    if mt in ("group", "group-stage", ""):
        if group:
            return f"Group {group}"
        if matchday:
            return f"Group Matchday {matchday}"
        return "Group Stage"
    # Unknown type — pass through with title case
    return mt.replace("-", " ").title()


def _parse_local_date(s: str) -> Optional[str]:
    """Parse 'MM/DD/YYYY HH:MM' to 'YYYY-MM-DD'. Time is dropped."""
    if not isinstance(s, str) or not s.strip():
        return None
    s = s.strip()
    # Take the date part only.
    date_part = s.split(" ", 1)[0]
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_part, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _coerce_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    if isinstance(v, int) and not isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip()
        if s == "" or s.lower() == "null":
            return None
        try:
            return int(s)
        except ValueError:
            return None
    return None


def _load_json(path: Path) -> Any:
    """Load a JSON file with safe encoding fallback."""
    if not path.exists():
        return None
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as fh:
                return json.load(fh)
        except UnicodeDecodeError:
            continue
        except json.JSONDecodeError as exc:
            log.warning("JSON decode error in %s: %s", path, exc)
            return None
    return None


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------
def _load_teams(root: Path) -> dict[str, dict[str, Any]]:
    data = _load_json(root / "football.teams.json") or []
    out: dict[str, dict[str, Any]] = {}
    for t in data:
        if not isinstance(t, dict):
            continue
        tid = t.get("id")
        if tid is None:
            continue
        out[str(tid)] = t
    return out


def _load_stadiums(root: Path) -> dict[str, dict[str, Any]]:
    data = _load_json(root / "football.stadiums.json") or []
    out: dict[str, dict[str, Any]] = {}
    for s in data:
        if not isinstance(s, dict):
            continue
        sid = s.get("id")
        if sid is None:
            continue
        out[str(sid)] = s
    return out


def _load_matchtables(root: Path) -> dict[str, list[dict[str, Any]]]:
    data = _load_json(root / "football.matchtables.json") or []
    out: dict[str, list[dict[str, Any]]] = {}
    for g in data:
        if not isinstance(g, dict):
            continue
        grp = g.get("group")
        teams = g.get("teams") or []
        if grp:
            out[str(grp)] = teams
    return out


# ---------------------------------------------------------------------------
# Per-match row
# ---------------------------------------------------------------------------
def _parse_match(
    m: dict[str, Any],
    teams_by_id: dict[str, dict[str, Any]],
    stadiums_by_id: dict[str, dict[str, Any]],
    tournament_year: int,
) -> Optional[dict[str, Any]]:
    """Build a single schema row from a match dict."""
    if not isinstance(m, dict):
        return None
    home = teams_by_id.get(str(m.get("home_team_id")))
    away = teams_by_id.get(str(m.get("away_team_id")))
    # For 2026 knockout matches the home/away team IDs are placeholders
    # ("0" or "W74") until the group stage resolves. We still keep the
    # row using the placeholder id as the team name so the schedule is
    # preserved. The `data_quality` field already tells the reader this
    # is not a real fixture.
    home_name = (home or {}).get("name_en") if home else None
    away_name = (away or {}).get("name_en") if away else None
    # Append the match id when team ids are placeholders so that two
    # knockout matches (both "TBD") on the same date+round do NOT get
    # collapsed by downstream de-duplication.
    raw_home_id = m.get("home_team_id")
    raw_away_id = m.get("away_team_id")
    match_id = m.get("id")
    is_placeholder_home = (raw_home_id in (None, "", "0", 0)) or home is None
    is_placeholder_away = (raw_away_id in (None, "", "0", 0)) or away is None
    if is_placeholder_home:
        home_name = f"(TBD-{match_id})" if match_id not in (None, "") else "(TBD)"
    if is_placeholder_away:
        away_name = f"(TBD-{match_id})" if match_id not in (None, "") else "(TBD)"
    if not home_name or not away_name:
        return None

    finished_raw = (m.get("finished") or "").upper()
    has_result = finished_raw == "TRUE"

    home_score = _coerce_int(m.get("home_score")) if has_result else None
    away_score = _coerce_int(m.get("away_score")) if has_result else None
    quality = "complete" if has_result else "scheduled_no_result"

    stadium = stadiums_by_id.get(str(m.get("stadium_id"))) or {}
    stadium_name = stadium.get("name_en") or stadium.get("fifa_name") or stadium.get("name")
    city = stadium.get("city_en")
    country = stadium.get("country_en")

    date_iso = _parse_local_date(m.get("local_date") or m.get("date") or "")

    round_label = _round_label(m.get("group"), m.get("matchday"), m.get("type"))

    # home_scorers / away_scorers may be a JSON-stringified list. We
    # don't keep scorer detail in the standard schema (out of scope
    # for Phase 1), but we record their presence in data_quality.
    home_scorers = m.get("home_scorers")
    away_scorers = m.get("away_scorers")
    if has_result and (not home_scorers or home_scorers == "null") and (not away_scorers or away_scorers == "null"):
        # No goalscorer record for a finished match — degrade to partial.
        quality = "partial"

    return {
        "competition": "World Cup",
        "season": str(tournament_year),
        "tournament_year": tournament_year,
        "round": round_label,
        "date": date_iso,
        "home_team": home_name,
        "away_team": away_name,
        "home_score": home_score,
        "away_score": away_score,
        "full_time_result": (
            "H" if (home_score is not None and away_score is not None and home_score > away_score) else
            "A" if (home_score is not None and away_score is not None and home_score < away_score) else
            "D" if (home_score is not None and away_score is not None) else
            ""
        ),
        "home_xg": np.nan,
        "away_xg": np.nan,
        "home_odds": np.nan,
        "draw_odds": np.nan,
        "away_odds": np.nan,
        "stadium": stadium_name,
        "city": city,
        "country": country,
        "source": "worldcup2026_json_repo",
        "data_quality": quality,
        "created_at": io_utils.now_iso(),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> dict[str, Any]:
    log.info("=== fetch_worldcup_2026_local starting ===")
    root = Path(os.environ.get("WORLDCUP_2026_LOCAL_DIR", DEFAULT_2026_DIR))
    log.info("2026 source dir: %s", root)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    summary: dict[str, Any] = {
        "source": "worldcup2026_json_repo",
        "local_dir": str(root),
        "tournament_year": 2026,
        "matches_total": 0,
        "matches_with_result": 0,
        "matches_scheduled": 0,
        "missing_matches": 0,
        "errors": [],
    }

    if not root.exists():
        summary["errors"].append(f"local_dir missing: {root}")
        log.error("local_dir missing: %s", root)
        _write_2026_overlay([], summary)
        return summary

    teams_by_id = _load_teams(root)
    stadiums_by_id = _load_stadiums(root)
    matchtables = _load_matchtables(root)
    log.info(
        "Loaded refs: teams=%s, stadiums=%s, groups=%s",
        len(teams_by_id), len(stadiums_by_id), len(matchtables),
    )

    raw_matches = _load_json(root / "football.matches.json") or []
    if not isinstance(raw_matches, list):
        summary["errors"].append("football.matches.json is not a list")
        raw_matches = []

    rows: list[dict[str, Any]] = []
    try:
        for m in raw_matches:
            row = _parse_match(m, teams_by_id, stadiums_by_id, 2026)
            if row is None:
                summary["missing_matches"] += 1
                continue
            rows.append(row)
            if row["data_quality"] == "scheduled_no_result":
                summary["matches_scheduled"] += 1
            else:
                summary["matches_with_result"] += 1
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"parse loop crashed: {exc}")
        log.exception("parse loop crashed: %s", exc)

    summary["matches_total"] = len(rows)
    _write_2026_overlay(rows, summary)
    log.info(
        "fetch_worldcup_2026_local done: total=%s scheduled=%s with_result=%s",
        summary["matches_total"], summary["matches_scheduled"], summary["matches_with_result"],
    )
    return summary


def _write_2026_overlay(rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    """Merge 2026 rows into the existing `worldcup_matches.csv`.

    The existing CSV may have rows for 2026 from `fetch_worldcup_local`
    (openfootball). We replace those 2026 rows entirely with our JSON
    version (which has more structured data: explicit group/matchday
    fields, normalized team ids, stadium metadata) and keep all
    pre-2026 rows untouched.
    """
    try:
        existing = io_utils.read_csv_robust(config.WORLDCUP_CSV)
    except Exception:
        existing = None
    if existing is None or existing.empty:
        existing = pd.DataFrame(columns=schemas.WORLDCUP_SCHEMA)

    # Drop all existing 2026 rows
    if "tournament_year" in existing.columns:
        existing = existing[existing["tournament_year"] != 2026]

    if rows:
        new_df = pd.DataFrame(rows, columns=schemas.WORLDCUP_SCHEMA)
        merged = pd.concat([existing, new_df], ignore_index=True, sort=False)
    else:
        merged = existing

    # Ensure schema column order
    for col in schemas.WORLDCUP_SCHEMA:
        if col not in merged.columns:
            merged[col] = np.nan
    merged = merged[schemas.WORLDCUP_SCHEMA]

    try:
        io_utils.write_csv_atomic(merged, config.WORLDCUP_CSV)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"write_csv failed: {exc}")
        log.error("write worldcup_matches.csv failed: %s", exc)

    # Append a 2026-specific entry to the sidecar summary so the
    # coverage report sees this data.
    try:
        sidecar = io_utils.load_summary(config.WORLDCUP_SUMMARY_JSON)
    except Exception:
        sidecar = {}
    overlays = sidecar.get("overlays", [])
    overlays.append(summary)
    sidecar["overlays"] = overlays
    sidecar["2026_source"] = "worldcup2026_json_repo"
    try:
        io_utils.save_summary(config.WORLDCUP_SUMMARY_JSON, sidecar)
    except Exception as exc:  # noqa: BLE001
        log.error("write worldcup summary failed: %s", exc)


if __name__ == "__main__":
    main()
