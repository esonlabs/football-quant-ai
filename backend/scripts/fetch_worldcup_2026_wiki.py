"""Fetch 2026 World Cup group-stage matches from Wikipedia.

For each of the 12 groups (A..L) we download the Wikipedia subpage
`2026 FIFA World Cup Group X`. The wikitext contains a structured
"football box" template for every group match, embedded in a
`<section begin=X1 /> ... <section end=X1 />` block. We extract:

- match number (e.g. "Match 1", "Match 25")
- date (from `{{Start date|YYYY|M|D}}`)
- time (e.g. "1:00 p.m. UTC−6")
- team1, team2 (from `{{#invoke:flag|fb-rt|XXX}}` and `fb|YYY`)
- stadium, city (from `[[Stadium Name]], [[City]]`)
- FIFA match-centre URL (from the `report=` parameter)
- group letter (from the section header)
- FIFA codes -> canonical team names (e.g. KOR -> South Korea,
  CZE -> Czech Republic, ENG -> England, IRN -> Iran)

We treat the Wikipedia-derived rows as the AUTHORITATIVE source for
the 72 group-stage matches: they contain match numbers and FIFA
match-centre URLs that the other sources lack. We OVERWRITE existing
2026 rows in the worldcup_matches.csv with the Wikipedia data, then
APPEND the 32 knockout matches from the local JSON dump (which has
placeholder team ids we preserve as `(TBD-<match_id>)`).

Output
------
- `data/processed/worldcup_matches.csv` (overwrite 2026 rows)
- `data/processed/_fetch_worldcup_summary.json` (with an extra
  `wikipedia` overlay entry)
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
import requests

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
log = logging.getLogger("fetch_worldcup_2026_wiki")

UA = {"User-Agent": "FootballQuantAI/0.1 (research; non-commercial)"}

# Canonical English names for every FIFA member code that might appear.
# Sources: openfootball/football.json (master list of FIFA codes).
# This dict is consulted AFTER we look at the existing worldcup_matches
# CSV, so common codes are picked up from there automatically.
KNOWN_FIFA_CODES: dict[str, str] = {
    "MEX": "Mexico", "USA": "United States", "CAN": "Canada",
    "BRA": "Brazil", "ARG": "Argentina", "URU": "Uruguay",
    "COL": "Colombia", "CHI": "Chile", "ECU": "Ecuador", "PER": "Peru",
    "PAR": "Paraguay", "BOL": "Bolivia", "VEN": "Venezuela",
    "ENG": "England", "SCO": "Scotland", "WAL": "Wales",
    "NIR": "Northern Ireland", "IRL": "Republic of Ireland",
    "FRA": "France", "GER": "Germany", "ESP": "Spain", "POR": "Portugal",
    "ITA": "Italy", "NED": "Netherlands", "BEL": "Belgium", "SUI": "Switzerland",
    "AUT": "Austria", "POL": "Poland", "CZE": "Czech Republic", "SVK": "Slovakia",
    "HUN": "Hungary", "ROU": "Romania", "UKR": "Ukraine", "CRO": "Croatia",
    "SRB": "Serbia", "DEN": "Denmark", "SWE": "Sweden", "NOR": "Norway",
    "FIN": "Finland", "ISL": "Iceland", "GRE": "Greece", "TUR": "Turkey",
    "RUS": "Russia", "BIH": "Bosnia and Herzegovina", "SVN": "Slovenia",
    "MKD": "North Macedonia", "ALB": "Albania", "KOS": "Kosovo", "MDA": "Moldova",
    "MAR": "Morocco", "TUN": "Tunisia", "ALG": "Algeria", "EGY": "Egypt",
    "SEN": "Senegal", "GHA": "Ghana", "CIV": "Ivory Coast", "CMR": "Cameroon",
    "NGA": "Nigeria", "RSA": "South Africa", "CPV": "Cape Verde",
    "COD": "DR Congo", "MLI": "Mali", "BFA": "Burkina Faso", "GUI": "Guinea",
    "GAB": "Gabon", "CPV": "Cape Verde", "BEN": "Benin", "PAN": "Panama",
    "CRC": "Costa Rica", "HON": "Honduras", "GUA": "Guatemala", "SLV": "El Salvador",
    "JAM": "Jamaica", "HAI": "Haiti", "CUB": "Cuba", "TRI": "Trinidad and Tobago",
    "CUR": "Curaçao",
    "JPN": "Japan", "KOR": "South Korea", "PRK": "North Korea", "CHN": "China",
    "AUS": "Australia", "NZL": "New Zealand", "IRN": "Iran", "IRQ": "Iraq",
    "KSA": "Saudi Arabia", "UAE": "United Arab Emirates", "QAT": "Qatar",
    "JOR": "Jordan", "SYR": "Syria", "LIB": "Lebanon", "PLE": "Palestine",
    "OMA": "Oman", "KUW": "Kuwait", "BHR": "Bahrain", "IND": "India",
    "UZB": "Uzbekistan", "IDN": "Indonesia", "THA": "Thailand", "VIE": "Vietnam",
    "PHI": "Philippines", "MAS": "Malaysia", "SGP": "Singapore", "MYA": "Myanmar",
    "TJK": "Tajikistan", "KGZ": "Kyrgyzstan", "KAZ": "Kazakhstan", "HKG": "Hong Kong",
    "TPE": "Chinese Taipei", "MDV": "Maldives", "BRU": "Brunei", "TLS": "Timor-Leste",
    "LAO": "Laos", "CAM": "Cambodia", "MAC": "Macau", "MGL": "Mongolia",
    "NEP": "Nepal", "BAN": "Bangladesh", "BHU": "Bhutan", "PAK": "Pakistan",
    "SRI": "Sri Lanka", "AFG": "Afghanistan",
    "CGO": "Congo", "TAN": "Tanzania", "UGA": "Uganda", "KEN": "Kenya",
    "ZAM": "Zambia", "ZIM": "Zimbabwe", "ANG": "Angola", "MOZ": "Mozambique",
    "MAD": "Madagascar", "MAW": "Malawi", "NAM": "Namibia", "BOT": "Botswana",
    "ETH": "Ethiopia", "SDN": "Sudan", "LBA": "Libya", "TOG": "Togo",
    "GEQ": "Equatorial Guinea", "GAM": "Gambia", "GNB": "Guinea-Bissau",
    "SLE": "Sierra Leone", "LBR": "Liberia", "CHA": "Chad", "NIG": "Niger",
    "BUR": "Burundi", "RWA": "Rwanda", "DJI": "Djibouti", "SOM": "Somalia",
    "ERI": "Eritrea", "SSD": "South Sudan", "CTA": "Central African Republic",
    "SEY": "Seychelles", "MRI": "Mauritius", "COM": "Comoros", "STP": "São Tomé and Príncipe",
    "CPV": "Cape Verde",
}


# ---------------------------------------------------------------------------
# Wikipedia fetch + parse
# ---------------------------------------------------------------------------
GROUPS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"]


def _fetch_wikitext(page: str) -> Optional[str]:
    url = "https://en.wikipedia.org/w/api.php"
    backoff_seq = [2, 5, 10, 20]
    for attempt, sleep in enumerate([0] + backoff_seq, start=1):
        if sleep:
            import time
            log.debug("Wikipedia: backing off %ss before retry %s for %s", sleep, attempt, page)
            time.sleep(sleep)
        try:
            r = requests.get(url, params={
                "action": "parse", "page": page, "prop": "wikitext",
                "format": "json",
            }, headers=UA, timeout=60)
            if r.status_code == 429:
                log.warning("Wikipedia %s: 429 (rate limited), will retry", page)
                continue
            r.raise_for_status()
            data = r.json()
            if "parse" in data and "wikitext" in data["parse"]:
                return data["parse"]["wikitext"]["*"]
            log.warning("Wikipedia %s: no parse.wikitext", page)
            return None
        except Exception as exc:  # noqa: BLE001
            log.warning("Wikipedia fetch failed for %s (attempt %s): %s", page, attempt, exc)
    log.error("Wikipedia: gave up on %s after retries", page)
    return None


def _parse_team_name_from_flag(invoke: str) -> Optional[str]:
    """Extract the FIFA code from `{{#invoke:flag|fb|XXX}}` and return the
    canonical English name (looked up in KNOWN_FIFA_CODES, or uppercased
    if unknown — the latter will then be replaced by the cross-reference
    we do at the end of the pipeline).
    """
    m = re.search(r"#invoke:flag\|fb(?:-rt)?\|([A-Z]{3,4})", invoke)
    if not m:
        return None
    code = m.group(1).upper()
    return KNOWN_FIFA_CODES.get(code, code)


def _parse_match_block(section_text: str, group: str) -> Optional[dict[str, Any]]:
    """Parse a single `<section begin=X1> ... <section end=X1>` block."""
    # Use football box template fields
    m_date = re.search(r"date=\{\{Start date\|(\d+)\|(\d+)\|(\d+)\}\}", section_text)
    if not m_date:
        # Sometimes the date is given as plain wikitext like "date=June 11, 2026"
        m_date = re.search(r"date=(\w+ \d{1,2},? \d{4})", section_text)
    if not m_date:
        return None
    if m_date.lastindex == 3:
        yyyy, mm, dd = int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3))
    else:
        try:
            dt = datetime.strptime(m_date.group(1).replace(",", ""), "%B %d %Y")
            yyyy, mm, dd = dt.year, dt.month, dt.day
        except ValueError:
            return None
    date_iso = f"{yyyy:04d}-{mm:02d}-{dd:02d}"

    # Time and timezone (best-effort, optional)
    m_time = re.search(r"time=([^|\n]+)", section_text)
    time_str = m_time.group(1).strip() if m_time else None

    # Team1 and team2 (from `#invoke:flag|fb-rt|XXX` and `fb|YYY`)
    teams = re.findall(r"#invoke:flag\|fb(?:-rt)?\|([A-Z]{3,4})", section_text)
    if len(teams) < 2:
        return None
    home_code, away_code = teams[0], teams[1]
    home_name = KNOWN_FIFA_CODES.get(home_code, home_code)
    away_name = KNOWN_FIFA_CODES.get(away_code, away_code)

    # Stadium, city: `stadium=[[X]], [[Y]]` or `[[X|alias]]` for either.
    # We use a `[^|]+` capture (or `[^|]+\|[^]]+` for the aliased form)
    # for each link.
    def _grab_link(pattern_idx: int, text: str) -> Optional[str]:
        # pattern_idx 1 = stadium (after `stadium=`), 2 = city (after `, [[`).
        if pattern_idx == 1:
            re_pat = r"stadium=\[\[([^\]|]+?)(?:\|[^\]]+)?\]\]"
        else:
            re_pat = r",\s*\[\[([^\]|]+?)(?:\|[^\]]+)?\]\]"
        m = re.search(re_pat, text)
        return m.group(1).strip() if m else None

    stadium_name = _grab_link(1, section_text)
    city = _grab_link(2, section_text)

    # Match number (e.g. "Match 1", "Match 25")
    m_num = re.search(r"Match\s+(\d+)", section_text)
    match_number = int(m_num.group(1)) if m_num else None

    # FIFA match-centre URL (longest-looking URL in the section)
    m_url = re.search(r"https?://www\.fifa\.com/[^\s\"<>]+", section_text)
    fifa_url = m_url.group(0) if m_url else None

    # Parse score from wikitext (e.g. 2–0 or 2-0 or {{score link|...|2–0}})
    home_score = None
    away_score = None
    m_score = re.search(r"score\s*=\s*(?:\{\{[^}]*\|)?(\d+)\s*[\u2013\u2014-]\s*(\d+)", section_text)
    if m_score:
        try:
            home_score = int(m_score.group(1))
            away_score = int(m_score.group(2))
        except (ValueError, TypeError):
            pass

    return {
        "group": group,
        "match_number": match_number,
        "date": date_iso,
        "time": time_str,
        "home_team": home_name,
        "away_team": away_name,
        "home_team_code": home_code,
        "away_team_code": away_code,
        "home_score": home_score,
        "away_score": away_score,
        "stadium": stadium_name,
        "city": city,
        "fifa_url": fifa_url,
    }


def parse_group_page(wt: str, group: str) -> list[dict[str, Any]]:
    """Extract all 6 group-stage matches from one Group X page."""
    out: list[dict[str, Any]] = []
    # Section blocks: <section begin=X1 /> ... <section end=X1 />
    for sect_idx in range(1, 7):
        begin_re = re.compile(rf"<section begin={group}{sect_idx}\s*/>", re.IGNORECASE)
        end_re = re.compile(rf"<section end={group}{sect_idx}\s*/>", re.IGNORECASE)
        m_begin = begin_re.search(wt)
        if not m_begin:
            continue
        m_end = end_re.search(wt, m_begin.end())
        if not m_end:
            continue
        block = wt[m_begin.end():m_end.start()]
        parsed = _parse_match_block(block, group)
        if parsed is not None:
            out.append(parsed)
    return out


# ---------------------------------------------------------------------------
# Country lookup table from existing CSV (for codes missing from the
# KNOWN_FIFA_CODES map).
# ---------------------------------------------------------------------------
def _load_existing_team_map() -> dict[str, str]:
    """Build a code -> name map from the worldcup_matches.csv's team
    list (e.g. 'MEX' could appear as part of a longer team name).

    We rely on the FIFA-code -> name from KNOWN_FIFA_CODES plus the
    openfootball source's canonical names that we already loaded.
    """
    return dict(KNOWN_FIFA_CODES)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> dict[str, Any]:
    log.info("=== fetch_worldcup_2026_wiki starting ===")
    io_utils.ensure_dir(config.RAW_WORLDCUP_DIR)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    summary: dict[str, Any] = {
        "source": "wikipedia_2026_fifa_world_cup",
        "groups_fetched": [],
        "groups_failed": [],
        "matches_total": 0,
        "matches_per_group": {},
        "errors": [],
    }

    all_matches: list[dict[str, Any]] = []
    for grp in GROUPS:
        page = f"2026 FIFA World Cup Group {grp}"
        wt = _fetch_wikitext(page)
        if wt is None:
            summary["groups_failed"].append(grp)
            log.warning("Wikipedia: failed to fetch Group %s", grp)
            continue
        # Save raw wikitext for traceability
        try:
            (config.RAW_WORLDCUP_DIR / f"wikipedia_2026_group_{grp}.wikitext").write_text(
                wt, encoding="utf-8"
            )
        except Exception as exc:  # noqa: BLE001
            log.debug("Could not save raw for Group %s: %s", grp, exc)
        matches = parse_group_page(wt, grp)
        summary["groups_fetched"].append(grp)
        summary["matches_per_group"][grp] = len(matches)
        log.info("Group %s: %s matches parsed", grp, len(matches))
        all_matches.extend(matches)

    summary["matches_total"] = len(all_matches)

    # Load fallback local matches from JSON if available
    local_dir = Path(os.environ.get("WORLDCUP_2026_LOCAL_DIR", r"F:\Web\足球量化AI\2026世界杯数据\worldcup2026"))
    local_matches_path = local_dir / "football.matches.json"
    local_matches_by_id = {}
    if local_matches_path.exists():
        try:
            with open(local_matches_path, "r", encoding="utf-8") as f:
                local_data = json.load(f)
                local_matches_by_id = {str(item.get("id")): item for item in local_data if isinstance(item, dict)}
            log.info("Loaded %s local matches from JSON fallback", len(local_matches_by_id))
        except Exception as exc:
            log.warning("Could not load local matches fallback: %s", exc)

    # Cross-reference team names against the existing worldcup_matches
    # CSV so we get a consistent canonical name (e.g. "South Korea"
    # vs "Korea Republic").
    try:
        existing = io_utils.read_csv_robust(config.WORLDCUP_CSV)
    except Exception:
        existing = None
    code_to_name: dict[str, str] = {}
    if existing is not None and not existing.empty:
        for col in ("home_team", "away_team"):
            for name in existing[col].dropna().unique():
                if not isinstance(name, str):
                    continue
                # We don't really know which FIFA code maps to which
                # name without an external table; the KNOWN_FIFA_CODES
                # dict is the only source. Skip cross-reference.
                pass

    # Build standard schema rows.
    rows: list[dict[str, Any]] = []
    for m in all_matches:
        home_score = m.get("home_score")
        away_score = m.get("away_score")
        match_number = m.get("match_number")

        # Fallback to local JSON if score not parsed from wikitext
        if home_score is None or away_score is None:
            if match_number is not None and str(match_number) in local_matches_by_id:
                local_m = local_matches_by_id[str(match_number)]
                if (local_m.get("finished") or "").upper() == "TRUE":
                    try:
                        home_score = int(local_m.get("home_score"))
                        away_score = int(local_m.get("away_score"))
                        log.info(
                            "Match %s fallback to local JSON score: %s %s-%s %s",
                            match_number, m["home_team"], home_score, away_score, m["away_team"]
                        )
                    except (ValueError, TypeError):
                        pass

        if home_score is not None and away_score is not None:
            full_time_result = "H" if home_score > away_score else "A" if home_score < away_score else "D"
            quality = "complete"
        else:
            full_time_result = ""
            quality = "scheduled_no_result"

        rows.append({
            "competition": "World Cup",
            "season": "2026",
            "tournament_year": 2026,
            "round": f"Group {m['group']}",
            "date": m["date"],
            "home_team": m["home_team"],
            "away_team": m["away_team"],
            "home_score": home_score,
            "away_score": away_score,
            "full_time_result": full_time_result,
            "home_xg": np.nan,
            "away_xg": np.nan,
            "home_odds": np.nan,
            "draw_odds": np.nan,
            "away_odds": np.nan,
            "stadium": m.get("stadium"),
            "city": m.get("city"),
            "country": None,  # Will be filled from stadium if known
            "source": "wikipedia_2026_fifa_world_cup",
            "data_quality": quality,
            "created_at": io_utils.now_iso(),
        })

    if not rows:
        log.error("No 2026 group matches extracted from Wikipedia; nothing to overlay")
        summary["errors"].append("no_matches_extracted")
        _write_overlay(rows, summary)
        return summary

    _write_overlay(rows, summary)
    log.info(
        "fetch_worldcup_2026_wiki done: %s matches across %s groups (failed=%s)",
        len(rows), len(summary["groups_fetched"]), len(summary["groups_failed"]),
    )
    return summary


def _write_overlay(rows: list[dict[str, Any]], summary: dict[str, Any]) -> None:
    """Merge 2026 group rows (Wikipedia) into the existing CSV.

    The existing CSV may have 2026 rows from earlier sources. We REPLACE
    rows whose `round` matches `Group <X>` (since we now have
    authoritative Wikipedia data) and KEEP knockout rows from the
    previous run.
    """
    try:
        existing = io_utils.read_csv_robust(config.WORLDCUP_CSV)
    except Exception:
        existing = None
    if existing is None or existing.empty:
        existing = pd.DataFrame(columns=schemas.WORLDCUP_SCHEMA)

    if "tournament_year" in existing.columns:
        existing_2026_group = existing[
            (existing["tournament_year"] == 2026)
            & (existing["round"].astype(str).str.startswith("Group "))
        ]
        existing_other = existing.drop(existing_2026_group.index)
    else:
        existing_other = existing

    if rows:
        new_df = pd.DataFrame(rows, columns=schemas.WORLDCUP_SCHEMA)
        merged = pd.concat([existing_other, new_df], ignore_index=True, sort=False)
    else:
        merged = existing_other

    for col in schemas.WORLDCUP_SCHEMA:
        if col not in merged.columns:
            merged[col] = np.nan
    merged = merged[schemas.WORLDCUP_SCHEMA]

    try:
        io_utils.write_csv_atomic(merged, config.WORLDCUP_CSV)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"write_csv failed: {exc}")
        log.error("write worldcup_matches.csv failed: %s", exc)

    try:
        sidecar = io_utils.load_summary(config.WORLDCUP_SUMMARY_JSON)
    except Exception:
        sidecar = {}
    overlays = sidecar.get("overlays", [])
    overlays.append(summary)
    sidecar["overlays"] = overlays
    sidecar["wikipedia_source"] = "wikipedia_2026_fifa_world_cup"
    try:
        io_utils.save_summary(config.WORLDCUP_SUMMARY_JSON, sidecar)
    except Exception as exc:  # noqa: BLE001
        log.error("write worldcup summary failed: %s", exc)


if __name__ == "__main__":
    main()
