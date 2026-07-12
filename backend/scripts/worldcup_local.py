"""Load World Cup matches from a local checkout of the openfootball/worldcup
repo (the text/.txt/.csv format, NOT the JSON one used by
fetch_worldcup_data.py).

Layout expected
---------------
    <root>/worldcup/<year>--<host>/
        cup.txt                # always present: groups + group-stage matches
        cup_finals.txt         # present from 1986 onwards: knockout matches
        cup_stadiums.csv       # present from 2014 onwards: venue metadata
        squads/                # out of scope for Phase 1

We never fabricate any value: every field comes from the text file. When
something can't be parsed (e.g. a malformed line), the line is skipped and
a warning is logged; the rest of the file still produces rows.

Public entry points
-------------------
- discover_years(root)              -> list[int]
- load_stadiums(year_dir)           -> dict[venue_name -> (city, country)]
- parse_cup_txt(text, year)         -> list[dict]  (match rows)
- load_year(year_dir)               -> list[dict]  (cup.txt + cup_finals.txt)
- load_all(root)                    -> pd.DataFrame
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------
YEAR_DIR_RE = re.compile(r"^(\d{4})--")


def discover_years(root: Path) -> list[int]:
    """Return the years present in <root>/worldcup/<year>--<host>/."""
    if not root.exists():
        return []
    years: list[int] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        m = YEAR_DIR_RE.match(child.name)
        if not m:
            continue
        years.append(int(m.group(1)))
    return years


# ---------------------------------------------------------------------------
# Stadiums CSV (2014+)
# ---------------------------------------------------------------------------
def load_stadiums(year_dir: Path) -> dict[str, dict[str, Optional[str]]]:
    """Parse `cup_stadiums.csv` if present.

    Returns a dict keyed by stadium NAME (casefold), value is
    {"city": ..., "country": ...}.  Country is left None (the file uses
    unicode coords not country codes).
    """
    csv_path = year_dir / "cup_stadiums.csv"
    if not csv_path.exists():
        return {}

    out: dict[str, dict[str, Optional[str]]] = {}
    try:
        text = csv_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = csv_path.read_text(encoding="latin-1")

    # Lines look like:
    # Kaliningrad,       UTC+2, Kaliningrad Stadium, 33973, ...
    # or with continuation lines (indented) for the same city.
    last_city: Optional[str] = None
    for line in text.splitlines():
        line = line.rstrip()
        if not line or line.startswith("#") or line.startswith("city,"):
            continue
        # Strip leading whitespace markers ("2>" etc. used as Markdown).
        line = line.lstrip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",") if p.strip() != ""]
        if len(parts) < 3:
            continue
        city = parts[0]
        # If only 1 column, it's a continuation of the previous city
        if len(parts) == 1 and last_city is not None:
            continue
        if len(parts) == 1:
            continue
        # parts[1] is timezone, parts[2] is stadium name
        stadium = parts[2] if len(parts) >= 3 else None
        if not stadium:
            continue
        last_city = city
        out[stadium.casefold()] = {"city": city, "country": None, "name": stadium}
    return out


# ---------------------------------------------------------------------------
# Match line parsing
# ---------------------------------------------------------------------------
# A "match line" is a line of the form:
#   "  France     4-1 (3-0)  Mexico    @ Estadio Pocitos, Montevideo"
# Variants:
#   "  Uruguay     2-1 (1-0)   Portugal       @ Fisht Stadium, Sochi"
#   "  Spain       1-1 a.e.t. (1-1, 1-1), 3-4 pen.    Russia         @ Luzhniki Stadium, Moscow"
#   "  France      4-3 (1-1)   Argentina      @ Kazan Arena, Kazan"
#
# Strategy: split on " @ " first to separate venue from the rest. Then
# from the rest extract <home_team>  <score-string>  <away_team>.

SCORE_RE = re.compile(
    r"""
    \s*
    (?P<h>\d+)\s*-\s*(?P<a>\d+)            # full-time score
    (?:\s*\(\s*(?P<ht_h>\d+)\s*-\s*(?P<ht_a>\d+)\s*\))?   # half-time (optional)
    (?:\s+a\.e\.t\.\s*\(\s*\d+\s*-\s*\d+\s*(?:,\s*\d+\s*-\s*\d+\s*)?\))?  # a.e.t.
    (?:\s*,\s*(?P<ph>\d+)\s*-\s*(?P<pa>\d+)\s*pen\.)?   # penalty shootout
    \s*
    """,
    re.VERBOSE,
)


def _split_team_score_team(rest: str) -> Optional[tuple[str, str, str]]:
    """Find the score in `rest` and split into (home, score_str, away).

    `rest` is the part of a match line BEFORE the " @ " venue marker.
    Three different layouts are observed in the corpus:

    1. "Brazil     3-1 (1-1)   Croatia"  (most common; pre-2014)
    2. "Brazil v Croatia   3-1 (1-1)"    (2014 cup.txt)
    3. "Russia      4-3 (1-1)   Argentina"  (2018+)

    For the "v" form we split on ' v ' / ' vs ' first.
    """
    # Form 2: explicit " v " / " vs " separator. We use the first such
    # occurrence (case-insensitive).
    v_match = re.search(r"\s+v[s]?\s+", rest, re.IGNORECASE)
    if v_match:
        home = rest[:v_match.start()].rstrip().split()[-1] if rest[:v_match.start()].strip() else ""
        after_v = rest[v_match.end():].lstrip()
        # Strip the venue marker (we should have been called with
        # rest = line up to "@", but be defensive).
        for sep in ("  @ ", " @ "):
            if sep in after_v:
                after_v = after_v.split(sep, 1)[0]
        after_v = after_v.rstrip()

        # Score (optional — 2026 schedule rows have none).
        score = re.search(r"\b(\d+)\s*-\s*(\d+)\b", after_v)
        if score:
            score_str = after_v[score.start():score.end()].strip()
            between = after_v[:score.start()].rstrip()
        else:
            score_str = ""
            between = after_v

        # Take the AWAY team as the ENTIRE string between the v-sep and
        # the score, then strip any leftover metadata tokens (a.e.t.,
        # pen., the half-time "(h-h)" paren). Multiple team tokens
        # joined by spaces, "&", hyphens, or apostrophes are all kept.
        between = re.sub(r"\s+a\.e\.t\..*", "", between, flags=re.IGNORECASE)
        between = re.sub(r"\s+pen\..*", "", between, flags=re.IGNORECASE)
        between = re.sub(r"\s+\(.*\)\s*$", "", between)
        between = between.strip()
        away = between
        return home, score_str, away

    # Form 1 / 3: find the score in `rest`.
    match = re.search(r"\b(\d+)\s*-\s*(\d+)\b", rest)
    if not match:
        return None
    start, end = match.span()
    left = rest[:start].rstrip()
    if not left:
        return None
    home = left.split()[-1] if left.split() else ""

    # The away team is whatever appears between the score token's END
    # and the next ' @ ' (the venue separator). Strip a.e.t./pen.
    # parenthetical metadata that sits in the middle.
    after_score = rest[end:].lstrip()
    away_part = after_score
    for sep in ("  @ ", " @ "):
        if sep in away_part:
            away_part = away_part.split(sep, 1)[0]
            break
    else:
        if " (" in away_part:
            away_part = away_part.split(" (", 1)[0]
    away_part = away_part.rstrip()
    if not away_part:
        return None
    # Drop trailing a.e.t. / pen. metadata if present.
    away_part = re.sub(r"\s+a\.e\.t\..*", "", away_part, flags=re.IGNORECASE)
    away_part = re.sub(r"\s+pen\..*", "", away_part, flags=re.IGNORECASE)
    away_part = re.sub(r"\s+\(.*\)\s*$", "", away_part)
    away_part = away_part.strip()
    if not away_part:
        return None
    # The away team is the trailing 1-2 capitalized tokens (with
    # " & " / apostrophes / hyphens allowed inside).
    tokens = away_part.split()
    if not tokens:
        return None
    team_tokens: list[str] = []
    for tok in reversed(tokens):
        if tok and not any(ch.isdigit() for ch in tok) and "," not in tok:
            team_tokens.insert(0, tok)
            if len(team_tokens) == 2:
                break
        else:
            break
    if not team_tokens:
        team_tokens = [tokens[-1]]
    away = " ".join(team_tokens)
    score_str = rest[start:end].strip()
    return home, score_str, away


def _parse_score(score_str: str) -> dict[str, Optional[int]]:
    """Parse e.g. '4-1 (3-0)' or '1-1 a.e.t. (1-1, 1-1), 3-4 pen.'."""
    m = re.match(
        r"\s*(?P<h>\d+)\s*-\s*(?P<a>\d+)"
        r"(?:\s*\(\s*(?P<ht_h>\d+)\s*-\s*(?P<ht_a>\d+)\s*\))?"
        r"(?:\s+a\.e\.t\.)?"
        r"(?:\s*,\s*(?P<ph>\d+)\s*-\s*(?P<pa>\d+)\s*pen\.)?",
        score_str.strip(),
    )
    if not m:
        return {"home_score": None, "away_score": None, "home_ht": None, "away_ht": None}
    return {
        "home_score": int(m.group("h")),
        "away_score": int(m.group("a")),
        "home_ht": int(m.group("ht_h")) if m.group("ht_h") else None,
        "away_ht": int(m.group("ht_a")) if m.group("ht_a") else None,
    }


# Year → host country (matches the JSON-source table in
# fetch_worldcup_data.py). We hard-code the full table here for the
# local source so we don't depend on the JSON fetcher.
YEAR_HOST_COUNTRY_LOCAL: dict[int, str] = {
    1930: "Uruguay", 1934: "Italy", 1938: "France", 1950: "Brazil",
    1954: "Switzerland", 1958: "Sweden", 1962: "Chile", 1966: "England",
    1970: "Mexico", 1974: "West Germany", 1978: "Argentina", 1982: "Spain",
    1986: "Mexico", 1990: "Italy", 1994: "United States", 1998: "France",
    2002: "Japan/South Korea", 2006: "Germany", 2010: "South Africa",
    2014: "Brazil", 2018: "Russia", 2022: "Qatar", 2026: "USA/Canada/Mexico",
}


# Month name → number, including abbreviations used in the .txt files.
MONTH_MAP: dict[str, int] = {
    "Jan": 1, "January": 1,
    "Feb": 2, "February": 2,
    "Mar": 3, "March": 3,
    "Apr": 4, "April": 4,
    "May": 5,
    "Jun": 6, "June": 6,
    "Jul": 7, "July": 7,
    "Aug": 8, "August": 8,
    "Sep": 9, "Sept": 9, "September": 9,
    "Oct": 10, "October": 10,
    "Nov": 11, "November": 11,
    "Dec": 12, "December": 12,
}

# Date line: "July 13" or "Sat Jun 30" (single date) or
# "▪ Matchday 1   |  Thu Jun 14" or "Fri Jul 6  - Sat Jul 7"
DATE_LINE_RE = re.compile(
    r"^\s*(?P<dow>(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s*)?"
    r"(?P<month>Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t)?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+(?P<day>\d{1,2})"
)


def _parse_date_line(line: str, year: int) -> Optional[str]:
    """Return 'YYYY-MM-DD' if the line looks like a date header."""
    m = DATE_LINE_RE.match(line)
    if not m:
        return None
    month = MONTH_MAP.get(m.group("month"))
    if not month:
        return None
    day = int(m.group("day"))
    try:
        return f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return None


# A match line is the one with " @ " and a score.
# Venue is the part after "@". Older years use "Stadium, City"; newer
# years (2026 schedule) sometimes use "City" only.
MATCH_LINE_RE = re.compile(r"@\s+([^,\n@]+?)(?:,\s*([^\n@]+?))?\s*$")


def _parse_match_line(
    line: str,
    *,
    year: int,
    current_round: str,
    current_date: Optional[str],
    current_time: Optional[str],
    stadiums: dict[str, dict[str, Optional[str]]],
) -> Optional[dict[str, Any]]:
    if "@" not in line:
        return None
    has_score = bool(re.search(r"\b\d+\s*-\s*\d+\b", line))
    has_v = bool(re.search(r"\s+v[s]?\s+", line, re.IGNORECASE))
    if not (has_score or has_v):
        return None

    # Split into "<rest> @ <venue>, <city>" using the LAST " @ " (some
    # lines have "@@" or spaces). Actually there's only one "@ " per
    # match line, so just use the first occurrence.
    at_idx = line.index("@")
    rest = line[:at_idx].strip()
    venue_part = line[at_idx + 1:].strip()

    # Parse venue: "Stadium Name, City" or just "City" (2026 schedule).
    venue_match = MATCH_LINE_RE.search(line)
    if not venue_match:
        return None
    venue_name = venue_match.group(1).strip()
    venue_city_raw = venue_match.group(2)
    venue_city = (venue_city_raw.strip() if venue_city_raw else "")
    # Drop trailing notes like "(X)" / "  # 1A - 2B"
    venue_city = re.sub(r"\s+\([^)]*\)\s*$", "", venue_city)
    venue_city = re.sub(r"\s*#.*$", "", venue_city).strip()

    # Lookup city from cup_stadiums.csv for consistency; fallback to
    # the inline city.
    stadium_info = stadiums.get(venue_name.casefold())
    city = (stadium_info or {}).get("city") or venue_city or None

    # Split <rest> into (home, score, away).
    parts = _split_team_score_team(rest)
    if not parts:
        log.debug("Could not split team/score/team from: %r", rest)
        return None
    home, score_str, away = parts

    # Parse score. If no score token was found, _split_team_score_team
    # returns score_str == ''. Treat as scheduled.
    if score_str:
        parsed_score = _parse_score(score_str)
        has_scores = parsed_score["home_score"] is not None and parsed_score["away_score"] is not None
    else:
        parsed_score = {"home_score": None, "away_score": None, "home_ht": None, "away_ht": None}
        has_scores = False

    if not has_scores:
        quality = "scheduled_no_result"
    elif stadium_info or venue_name:
        quality = "complete"
    else:
        quality = "partial"

    return {
        "competition": "World Cup",
        "season": str(year),
        "tournament_year": year,
        "round": current_round,
        "date": current_date,
        "home_team": home,
        "away_team": away,
        "home_score": parsed_score["home_score"],
        "away_score": parsed_score["away_score"],
        "full_time_result": (
            "H" if (parsed_score["home_score"] is not None and parsed_score["away_score"] is not None
                    and parsed_score["home_score"] > parsed_score["away_score"]) else
            "A" if (parsed_score["home_score"] is not None and parsed_score["away_score"] is not None
                    and parsed_score["home_score"] < parsed_score["away_score"]) else
            "D" if (parsed_score["home_score"] is not None and parsed_score["away_score"] is not None) else
            ""
        ),
        "home_xg": np.nan,
        "away_xg": np.nan,
        "home_odds": np.nan,
        "draw_odds": np.nan,
        "away_odds": np.nan,
        "stadium": venue_name or None,
        "city": city,
        "country": YEAR_HOST_COUNTRY_LOCAL.get(year),
        "source": "openfootball_worldcup_repo",
        "data_quality": quality,
        "time": current_time,
    }


# ---------------------------------------------------------------------------
# Round header detection
# ---------------------------------------------------------------------------
ROUND_HEADER_RE = re.compile(
    r"^\s*▪\s*(?P<name>[^\n|]+?)\s*(?:\|\s*(?P<date>.*))?\s*$"
)


def _parse_round_header(line: str) -> Optional[tuple[str, Optional[str]]]:
    m = ROUND_HEADER_RE.match(line)
    if not m:
        return None
    return m.group("name").strip(), (m.group("date").strip() or None)


# ---------------------------------------------------------------------------
# Top-level per-year parser
# ---------------------------------------------------------------------------
def _parse_cup_txt_inner(
    text: str,
    year: int,
    stadiums: dict[str, dict[str, Optional[str]]],
) -> list[dict[str, Any]]:
    """Parse a cup.txt (or cup_finals.txt) blob into match rows."""
    rows: list[dict[str, Any]] = []
    current_round = ""
    current_date: Optional[str] = None
    current_time: Optional[str] = None

    for raw_line in text.splitlines():
        # Skip comments and blank
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue

        # Round headers (start with "▪ ")
        stripped = raw_line.strip()
        if stripped.startswith("▪"):
            m = re.match(r"▪\s+(.+?)(?:\s*\|\s*(.+))?$", stripped)
            if m:
                current_round = m.group(1).strip()
            continue
        if stripped.startswith("="):
            # Header like "= World Cup 2018       # in Russia"
            continue

        # Is this a date header (e.g. "Thu Jun 14" or "Fri Jul 6  - Sat Jul 7")?
        # If the line ALSO has a score and a venue, we want to process
        # it as a match line, NOT a date header. So we don't `continue`
        # — we just record the date and let the match branch pick it up.
        m = DATE_LINE_RE.match(raw_line)
        if m:
            current_date = _parse_date_line(raw_line, year)
            current_time = None
            # If the rest of the line (after the date) has "@" and a
            # score, the match is on the SAME line. Continue to the
            # match branch instead of bailing out.
            if "@" not in raw_line or not re.search(r"\b\d+\s*-\s*\d+\b", raw_line):
                continue

        # Time-of-day at the start of a line. Many lines look like
        # " 17:00 UTC+3   France  4-1  Mexico  @ ..." — the time and the
        # match live on the SAME line. We just record the time and fall
        # through so the match-line branch below picks it up.
        time_match = re.match(r"^\s*(\d{1,2}:\d{2})\s*UTC", raw_line)
        if time_match:
            current_time = time_match.group(1)
            # fall through

        # Skip lines that are clearly goalscorer notes. Goalscorer
        # lines start with whitespace + "(" + NON-digit. Match-numbered
        # schedule lines like "  (74) 16:00 UTC-..." have a digit right
        # after the paren; we let those through to be parsed as matches.
        stripped_l = raw_line.lstrip()
        if stripped_l.startswith("("):
            if len(stripped_l) > 1 and stripped_l[1].isdigit():
                # match-numbered line; fall through
                pass
            else:
                continue

        # Match line: must have "@" AND either a score OR a "v" separator.
        has_score = bool(re.search(r"\b\d+\s*-\s*\d+\b", raw_line))
        has_v = bool(re.search(r"\s+v[s]?\s+", raw_line, re.IGNORECASE))
        if "@" in raw_line and (has_score or has_v):
            try:
                row = _parse_match_line(
                    raw_line,
                    year=year,
                    current_round=current_round,
                    current_date=current_date,
                    current_time=current_time,
                    stadiums=stadiums,
                )
            except Exception as exc:  # noqa: BLE001
                log.warning("Bad match line in %s: %r (%s)", year, raw_line, exc)
                row = None
            if row is not None:
                rows.append(row)
            current_time = None

    return rows


def parse_cup_txt(
    text: str,
    year: int,
    stadiums: dict[str, dict[str, Optional[str]]],
) -> list[dict[str, Any]]:
    return _parse_cup_txt_inner(text, year, stadiums)


def load_year(year_dir: Path) -> list[dict[str, Any]]:
    """Load all matches for one year dir."""
    year_match = YEAR_DIR_RE.match(year_dir.name)
    if not year_match:
        return []
    year = int(year_match.group(1))
    stadiums = load_stadiums(year_dir)
    all_rows: list[dict[str, Any]] = []

    cup_path = year_dir / "cup.txt"
    if cup_path.exists():
        try:
            text = cup_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = cup_path.read_text(encoding="latin-1")
        all_rows.extend(parse_cup_txt(text, year, stadiums))

    finals_path = year_dir / "cup_finals.txt"
    if finals_path.exists():
        try:
            text = finals_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = finals_path.read_text(encoding="latin-1")
        all_rows.extend(parse_cup_txt(text, year, stadiums))

    return all_rows


def load_all(root: Path) -> pd.DataFrame:
    """Load every year under <root>/<year>--<host>/ into a DataFrame."""
    years = discover_years(root)
    log.info("Local worldcup repo years discovered: %s", years)
    rows: list[dict[str, Any]] = []
    for year in years:
        year_dir = root / f"{year}--{_year_host_slug(root, year)}"
        if not year_dir.exists():
            # Fall back to a glob if the slug is unknown
            candidates = [d for d in root.iterdir() if d.is_dir() and d.name.startswith(f"{year}--")]
            if not candidates:
                log.warning("No year dir for %s", year)
                continue
            year_dir = candidates[0]
        try:
            year_rows = load_year(year_dir)
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to load %s: %s", year_dir, exc)
            continue
        log.info("  %s: %s matches", year, len(year_rows))
        rows.extend(year_rows)
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def _year_host_slug(root: Path, year: int) -> str:
    """Best-effort guess for the host slug used in folder names."""
    for d in root.iterdir():
        if d.is_dir() and d.name.startswith(f"{year}--"):
            return d.name.split("--", 1)[1]
    return ""
