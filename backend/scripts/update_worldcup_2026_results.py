"""Update the 2026 World Cup to the latest confirmed public results.

The updater reads the two structured score tables on FourFourTwo's live
results page, validates the expected 72 group matches, merges the remaining
official schedule, and atomically replaces the duplicated 2026 rows in:

- ``data/processed/worldcup_matches.csv``
- ``data/processed/all_matches.csv``
- ``data/football_quant_ai.sqlite``

Scores that are not yet final are never inferred. Penalty shoot-outs keep the
120-minute match score because the current schema has no shoot-out columns.
"""
from __future__ import annotations

import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Any

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
DB_PATH = DATA_DIR / "football_quant_ai.sqlite"
WORLDCUP_CSV = PROCESSED_DIR / "worldcup_matches.csv"
ALL_MATCHES_CSV = PROCESSED_DIR / "all_matches.csv"

RESULTS_URL = (
    "https://www.fourfourtwo.com/competition/"
    "all-of-the-world-cup-scores-so-far-at-the-2026-tournament"
)
USER_AGENT = "FootballQuantAI/1.0 (open-source data update)"

NAME_ALIASES = {
    "Czechia": "Czech Republic",
    "Turkiye": "Turkey",
    "USA": "United States",
    "Curacao": "Curaçao",
    "Cape Verde Islands": "Cape Verde",
}

# Confirmed bracket/schedule after the first two quarter-finals. Rows already
# present on the live-results page are automatically omitted.
REMAINING_SCHEDULE = [
    ("2026-07-11", "Quarter-finals", "Norway", "England"),
    ("2026-07-11", "Quarter-finals", "Argentina", "Switzerland"),
    ("2026-07-14", "Semi-finals", "France", "Spain"),
    ("2026-07-15", "Semi-finals", "(TBD-102-HOME)", "(TBD-102-AWAY)"),
    ("2026-07-18", "Third-place Playoff", "(TBD-103-HOME)", "(TBD-103-AWAY)"),
    ("2026-07-19", "Final", "(TBD-104-HOME)", "(TBD-104-AWAY)"),
]


def _canonical_name(value: Any) -> str:
    name = " ".join(str(value).strip().split())
    return NAME_ALIASES.get(name, name)


def _iso_date(value: Any) -> str:
    return datetime.strptime(f"{value} 2026", "%B %d %Y").date().isoformat()


def _score(value: Any) -> tuple[int, int]:
    match = re.match(r"\s*(\d+)\s*-\s*(\d+)", str(value))
    if not match:
        raise ValueError(f"Unparseable final score: {value!r}")
    return int(match.group(1)), int(match.group(2))


def fetch_confirmed_results() -> tuple[list[dict[str, Any]], str]:
    response = requests.get(
        RESULTS_URL,
        headers={"User-Agent": USER_AGENT},
        timeout=45,
    )
    response.raise_for_status()
    tables = pd.read_html(StringIO(response.text))
    if len(tables) < 2:
        raise RuntimeError("Results page did not contain group and knockout tables")
    group, knockout = tables[0], tables[1]
    required_group = {"Date", "Group", "Fixture", "Score"}
    required_knockout = {"Date", "Round", "Fixture", "Score"}
    if not required_group.issubset(group.columns) or not required_knockout.issubset(knockout.columns):
        raise RuntimeError("Unexpected results-table columns")
    if len(group) != 72:
        raise RuntimeError(f"Expected 72 group matches, received {len(group)}")

    modified_match = re.search(
        r'<meta property="article:modified_time" content="([^"]+)"', response.text
    )
    source_updated_at = modified_match.group(1) if modified_match else "unknown"

    rows: list[dict[str, Any]] = []
    for table, round_column in ((group, "Group"), (knockout, "Round")):
        for record in table.to_dict(orient="records"):
            fixture = str(record["Fixture"])
            if " vs " not in fixture:
                raise ValueError(f"Unparseable fixture: {fixture!r}")
            home, away = fixture.split(" vs ", 1)
            hs, as_ = _score(record["Score"])
            round_name = (
                f"Group {record[round_column]}"
                if round_column == "Group"
                else str(record[round_column])
            )
            rows.append({
                "competition": "World Cup",
                "season": "2026",
                "tournament_year": 2026,
                "round": round_name,
                "date": _iso_date(record["Date"]),
                "home_team": _canonical_name(home),
                "away_team": _canonical_name(away),
                "home_score": hs,
                "away_score": as_,
                "full_time_result": "H" if hs > as_ else "A" if hs < as_ else "D",
                "source": RESULTS_URL,
                "data_quality": "complete",
            })
    return rows, source_updated_at


def _metadata_index(frame: pd.DataFrame) -> dict[tuple[str, str, str], dict[str, Any]]:
    index: dict[tuple[str, str, str], dict[str, Any]] = {}
    subset = frame[frame["tournament_year"].astype(str).str.replace(".0", "", regex=False) == "2026"]
    for record in subset.to_dict(orient="records"):
        key = (
            str(record.get("date") or record.get("match_date") or "")[:10],
            _canonical_name(record.get("home_team")),
            _canonical_name(record.get("away_team")),
        )
        current = index.get(key, {})
        candidate = {
            "stadium": record.get("stadium"),
            "city": record.get("city"),
            "country": record.get("country"),
        }
        if not current or (pd.isna(current.get("stadium")) and not pd.isna(candidate.get("stadium"))):
            index[key] = candidate
    return index


def build_canonical_rows(results: list[dict[str, Any]], old_worldcup: pd.DataFrame) -> pd.DataFrame:
    completed_keys = {
        (r["date"], r["home_team"], r["away_team"])
        for r in results
    }
    rows = list(results)
    for match_date, round_name, home, away in REMAINING_SCHEDULE:
        if (match_date, home, away) in completed_keys:
            continue
        rows.append({
            "competition": "World Cup",
            "season": "2026",
            "tournament_year": 2026,
            "round": round_name,
            "date": match_date,
            "home_team": home,
            "away_team": away,
            "home_score": None,
            "away_score": None,
            "full_time_result": None,
            "source": "FIFA World Cup 2026 official schedule",
            "data_quality": "scheduled_no_result",
        })

    if len(rows) != 104:
        raise RuntimeError(
            f"Canonical 2026 dataset must contain 104 matches, got {len(rows)}. "
            "Update REMAINING_SCHEDULE for newly completed matches."
        )

    metadata = _metadata_index(old_worldcup)
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for row in rows:
        key = (row["date"], row["home_team"], row["away_team"])
        row.update(metadata.get(key, {}))
        row.setdefault("home_xg", None)
        row.setdefault("away_xg", None)
        row.setdefault("home_odds", None)
        row.setdefault("draw_odds", None)
        row.setdefault("away_odds", None)
        row.setdefault("stadium", None)
        row.setdefault("city", None)
        row.setdefault("country", None)
        row["created_at"] = created_at
    return pd.DataFrame(rows).sort_values(["date", "round", "home_team"]).reset_index(drop=True)


def _replace_csv(path: Path, canonical: pd.DataFrame) -> None:
    frame = pd.read_csv(path, low_memory=False)
    year = frame["tournament_year"].astype(str).str.replace(".0", "", regex=False)
    keep = ~((frame["competition"] == "World Cup") & (year == "2026"))
    canonical_aligned = canonical.reindex(columns=frame.columns)
    output = pd.concat([frame.loc[keep], canonical_aligned], ignore_index=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    output.to_csv(temp, index=False, encoding="utf-8")
    temp.replace(path)


def _team_id(conn: sqlite3.Connection, name: str, competition_id: int) -> int:
    row = conn.execute("SELECT id FROM teams WHERE name = ?", (name,)).fetchone()
    if row:
        return int(row[0])
    cursor = conn.execute(
        "INSERT INTO teams (name, competition_id) VALUES (?, ?)",
        (name, competition_id),
    )
    return int(cursor.lastrowid)


def replace_database(canonical: pd.DataFrame) -> Path:
    backup = DB_PATH.with_name(
        f"{DB_PATH.name}.bak.worldcup2026-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    )
    shutil.copy2(DB_PATH, backup)
    with sqlite3.connect(DB_PATH) as conn:
        competition_id = int(
            conn.execute("SELECT id FROM competitions WHERE name = 'World Cup'").fetchone()[0]
        )
        conn.execute(
            "DELETE FROM matches WHERE competition_id = ? AND season = '2026'",
            (competition_id,),
        )
        for record in canonical.to_dict(orient="records"):
            home_id = _team_id(conn, str(record["home_team"]), competition_id)
            away_id = _team_id(conn, str(record["away_team"]), competition_id)
            hs = None if pd.isna(record.get("home_score")) else int(record["home_score"])
            as_ = None if pd.isna(record.get("away_score")) else int(record["away_score"])
            conn.execute(
                """
                INSERT INTO matches (
                    competition_id, season, tournament_year, round, match_date,
                    home_team_id, away_team_id, home_score, away_score,
                    full_time_result, stadium, city, country, source,
                    data_quality, created_at
                ) VALUES (?, '2026', 2026, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    competition_id, record.get("round"), record.get("date"), home_id, away_id,
                    hs, as_, record.get("full_time_result"),
                    None if pd.isna(record.get("stadium")) else record.get("stadium"),
                    None if pd.isna(record.get("city")) else record.get("city"),
                    None if pd.isna(record.get("country")) else record.get("country"),
                    record.get("source"), record.get("data_quality"), record.get("created_at"),
                ),
            )
        # Remove obsolete placeholder teams only when no match references them.
        conn.execute(
            """
            DELETE FROM teams
            WHERE (name GLOB 'W[0-9]*' OR name GLOB 'L[0-9]*' OR name LIKE '(TBD-%')
              AND id NOT IN (SELECT home_team_id FROM matches)
              AND id NOT IN (SELECT away_team_id FROM matches)
            """
        )
    return backup


def main() -> int:
    results, source_updated_at = fetch_confirmed_results()
    old_worldcup = pd.read_csv(WORLDCUP_CSV, low_memory=False)
    canonical = build_canonical_rows(results, old_worldcup)
    backup = replace_database(canonical)
    _replace_csv(WORLDCUP_CSV, canonical)
    _replace_csv(ALL_MATCHES_CSV, canonical)
    print(
        f"Updated World Cup 2026: {len(canonical)} matches, "
        f"{canonical['home_score'].notna().sum()} completed, "
        f"{canonical['home_score'].isna().sum()} scheduled."
    )
    print(f"Results source modified at: {source_updated_at}")
    print(f"Database backup: {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
