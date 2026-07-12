"""Fetch the five major European leagues from football-data.co.uk.

For each league (E0, SP1, I1, D1, F1) and each season (1993/94 .. current)
we attempt two URL patterns:

  1. https://www.football-data.co.uk/mmz4281/{YYZZ}/{league}.csv   (historical)
  2. https://www.football-data.co.uk/{league}.csv                (current season)

If both 404 we mark the season as missing and continue. CSVs are
encoded in latin-1 historically and utf-8 more recently; we try both.

Robustness rules
----------------
- 4xx (e.g. 404) is not retried — the file genuinely doesn't exist.
- 5xx, timeout, connection error: retried up to `RETRY_MAX` times.
- CSV parse failure is logged and the season is skipped (no crash).
- Missing columns simply leave the corresponding field as NaN; we do
  NOT invent values.

We do NOT use Mock Data. Missing seasons are recorded in the sidecar
summary JSON and surface in the coverage report.
"""
from __future__ import annotations

import logging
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
    from scripts import (  # type: ignore  # noqa: E402
        config,
        football_data_mapper as fd_mapper,
        http_client,
        io_utils,
        schemas,
    )
else:
    from . import (  # noqa: E402
        config,
        football_data_mapper as fd_mapper,
        http_client,
        io_utils,
        schemas,
    )

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("fetch_league_data")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _candidate_urls(league_code: str, yyzz: str, is_current: bool) -> list[str]:
    """Return the list of URLs to try, in order."""
    base = config.FOOTBALL_DATA_BASE_URL.rstrip("/")
    urls: list[str] = []
    if is_current:
        urls.append(config.FOOTBALL_DATA_CURRENT_URL.format(base=base, league=league_code))
        urls.append(
            config.FOOTBALL_DATA_HISTORICAL_URL.format(base=base, yyzz=yyzz, league=league_code)
        )
    else:
        urls.append(
            config.FOOTBALL_DATA_HISTORICAL_URL.format(base=base, yyzz=yyzz, league=league_code)
        )
        urls.append(config.FOOTBALL_DATA_CURRENT_URL.format(base=base, league=league_code))
    return urls


def _read_csv_bytes(content: bytes) -> Optional[pd.DataFrame]:
    """Try to parse a CSV bytes payload across encodings."""
    import io as _io

    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            df = pd.read_csv(_io.BytesIO(content), encoding=enc, low_memory=False)
            if df is None or df.empty:
                return None
            return df
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            return None
        except Exception as exc:  # noqa: BLE001
            log.debug("parse with %s failed: %s", enc, exc)
            continue
    return None


def _map_season(
    df: pd.DataFrame,
    league_code: str,
    competition: str,
    country: str,
    human_season: str,
) -> pd.DataFrame:
    """Map a raw football-data.co.uk DataFrame onto LEAGUE_SCHEMA."""
    if df is None or df.empty:
        return pd.DataFrame(columns=schemas.LEAGUE_SCHEMA)

    # Date
    date_raw = fd_mapper.pick_string(df, ["Date"])
    parsed_dates = pd.to_datetime(date_raw, dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")

    # Teams
    home_team = fd_mapper.pick_string(df, ["HomeTeam"])
    away_team = fd_mapper.pick_string(df, ["AwayTeam"])

    # Scores
    home_score = fd_mapper.pick_numeric(df, ["FTHG"]).astype("Int64")
    away_score = fd_mapper.pick_numeric(df, ["FTAG"]).astype("Int64")
    ftr = fd_mapper.pick_string(df, ["FTR"])

    # Half-time
    ht_home = fd_mapper.pick_numeric(df, ["HTHG"]).astype("Int64")
    ht_away = fd_mapper.pick_numeric(df, ["HTAG"]).astype("Int64")
    htr = fd_mapper.pick_string(df, ["HTR"])

    # Shots / corners / fouls / cards
    home_shots = fd_mapper.pick_numeric(df, ["HS"]).astype("Int64")
    away_shots = fd_mapper.pick_numeric(df, ["AS"]).astype("Int64")
    home_sot = fd_mapper.pick_numeric(df, ["HST"]).astype("Int64")
    away_sot = fd_mapper.pick_numeric(df, ["AST"]).astype("Int64")
    home_corners = fd_mapper.pick_numeric(df, ["HC"]).astype("Int64")
    away_corners = fd_mapper.pick_numeric(df, ["AC"]).astype("Int64")
    home_fouls = fd_mapper.pick_numeric(df, ["HF"]).astype("Int64")
    away_fouls = fd_mapper.pick_numeric(df, ["AF"]).astype("Int64")
    home_yellow = fd_mapper.pick_numeric(df, ["HY"]).astype("Int64")
    away_yellow = fd_mapper.pick_numeric(df, ["AY"]).astype("Int64")
    home_red = fd_mapper.pick_numeric(df, ["HR"]).astype("Int64")
    away_red = fd_mapper.pick_numeric(df, ["AR"]).astype("Int64")

    # xG (rare, only recent seasons)
    home_xg = pd.to_numeric(fd_mapper.pick_numeric(df, ["HxG"]), errors="coerce")
    away_xg = pd.to_numeric(fd_mapper.pick_numeric(df, ["AxG"]), errors="coerce")

    # Odds (priority chain)
    home_odds = pd.to_numeric(fd_mapper.pick_odds(df, "home"), errors="coerce")
    draw_odds = pd.to_numeric(fd_mapper.pick_odds(df, "draw"), errors="coerce")
    away_odds = pd.to_numeric(fd_mapper.pick_odds(df, "away"), errors="coerce")

    out = pd.DataFrame({
        "competition": competition,
        "country": country,
        "league_code": league_code,
        "season": human_season,
        "match_date": parsed_dates,
        "home_team": home_team.values,
        "away_team": away_team.values,
        "home_score": home_score.values,
        "away_score": away_score.values,
        "full_time_result": ftr.values,
        "half_time_home_score": ht_home.values,
        "half_time_away_score": ht_away.values,
        "half_time_result": htr.values,
        "home_shots": home_shots.values,
        "away_shots": away_shots.values,
        "home_shots_on_target": home_sot.values,
        "away_shots_on_target": away_sot.values,
        "home_corners": home_corners.values,
        "away_corners": away_corners.values,
        "home_fouls": home_fouls.values,
        "away_fouls": away_fouls.values,
        "home_yellow_cards": home_yellow.values,
        "away_yellow_cards": away_yellow.values,
        "home_red_cards": home_red.values,
        "away_red_cards": away_red.values,
        "home_xg": home_xg.values,
        "away_xg": away_xg.values,
        "home_odds": home_odds.values,
        "draw_odds": draw_odds.values,
        "away_odds": away_odds.values,
        "source": "football-data.co.uk",
        "data_quality": np.nan,  # filled below
        "created_at": io_utils.now_iso(),
    }, columns=schemas.LEAGUE_SCHEMA)

    # Data quality: complete if home/away scores and FTR are present.
    has_result = out["home_score"].notna() & out["away_score"].notna() & out["full_time_result"].notna()
    out.loc[has_result, "data_quality"] = "complete"
    out.loc[~has_result & out["home_team"].notna(), "data_quality"] = "partial"

    return out


# ---------------------------------------------------------------------------
# Per-league / per-season download
# ---------------------------------------------------------------------------
def _download_one(league: dict[str, Any], yyzz: str, human: str, is_current: bool) -> dict[str, Any]:
    code = league["code"]
    competition = league["competition"]
    country = league["country"]

    record: dict[str, Any] = {
        "league_code": code,
        "competition": competition,
        "season": human,
        "yyzz": yyzz,
        "status": "missing",
        "url": None,
        "rows": 0,
        "error": None,
        "raw_path": None,
    }

    raw_dir = config.RAW_LEAGUE_DIR / code
    io_utils.ensure_dir(raw_dir)
    raw_path = raw_dir / f"{code}_{yyzz}.csv"

    for url in _candidate_urls(code, yyzz, is_current):
        record["url"] = url
        ok, content, status, err = http_client.safe_get(url)
        if not ok or content is None:
            # 404 or transport error; try next URL.
            if status == 404:
                log.debug("404 for %s %s at %s", code, human, url)
            else:
                log.warning("Fetch failed %s %s at %s: %s", code, human, url, err)
            continue

        # Save the raw CSV.
        try:
            io_utils.write_bytes_atomic(content, raw_path)
            record["raw_path"] = str(raw_path)
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not save raw CSV for %s %s: %s", code, human, exc)

        # Parse + map.
        df = _read_csv_bytes(content)
        if df is None:
            record["status"] = "failed"
            record["error"] = "csv_parse_failed"
            log.warning("CSV parse failed for %s %s", code, human)
            return record

        try:
            mapped = _map_season(df, code, competition, country, human)
        except Exception as exc:  # noqa: BLE001
            record["status"] = "failed"
            record["error"] = f"mapping_failed: {exc}"
            log.exception("Mapping failed for %s %s: %s", code, human, exc)
            return record

        record["status"] = "ok"
        record["rows"] = len(mapped)
        record["mapped_df"] = mapped
        log.info("OK %s %s rows=%s from %s", code, human, len(mapped), url)
        return record

    # All URLs failed for this season.
    if record["url"] is None:
        record["error"] = "no_candidate_url"
    elif "404" in str(record.get("error") or ""):
        record["error"] = "404_not_found"
    else:
        # Was a non-404 error from the last attempt; keep err if present.
        pass
    log.warning("Season missing: %s %s (urls tried: %s)", code, human, _candidate_urls(code, yyzz, is_current))
    return record


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> dict[str, Any]:
    log.info("=== fetch_league_data starting ===")
    io_utils.ensure_dir(config.RAW_LEAGUE_DIR)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    summary: dict[str, Any] = {
        "source": "football-data.co.uk",
        "leagues": {},
        "totals": {
            "seasons_attempted": 0,
            "seasons_ok": 0,
            "seasons_missing": 0,
            "seasons_failed": 0,
            "rows": 0,
        },
        "errors": [],
    }

    all_dfs: list[pd.DataFrame] = []
    current_yyzz = config.current_season_pair()

    try:
        for league in config.LEAGUES:
            code = league["code"]
            log.info("--- League %s (%s) ---", code, league["competition"])
            league_record: dict[str, Any] = {
                "competition": league["competition"],
                "country": league["country"],
                "code": code,
                "seasons": [],
                "ok_count": 0,
                "missing_count": 0,
                "failed_count": 0,
                "rows": 0,
            }
            season_dfs: list[pd.DataFrame] = []

            for yyzz, human in config.league_season_pairs():
                summary["totals"]["seasons_attempted"] += 1
                is_current = yyzz == current_yyzz
                rec = _download_one(league, yyzz, human, is_current=is_current)
                # Strip DataFrame from the record before serialising to JSON.
                mapped_df = rec.pop("mapped_df", None)
                league_record["seasons"].append(rec)
                if rec["status"] == "ok":
                    league_record["ok_count"] += 1
                    summary["totals"]["seasons_ok"] += 1
                    if mapped_df is not None:
                        season_dfs.append(mapped_df)
                        league_record["rows"] += len(mapped_df)
                elif rec["status"] == "failed":
                    league_record["failed_count"] += 1
                    summary["totals"]["seasons_failed"] += 1
                else:  # missing
                    league_record["missing_count"] += 1
                    summary["totals"]["seasons_missing"] += 1

            if season_dfs:
                league_df = pd.concat(season_dfs, ignore_index=True, sort=False)
                # Re-order columns to schema.
                for col in schemas.LEAGUE_SCHEMA:
                    if col not in league_df.columns:
                        league_df[col] = np.nan
                league_df = league_df[schemas.LEAGUE_SCHEMA]
                all_dfs.append(league_df)
                summary["totals"]["rows"] += len(league_df)

            summary["leagues"][code] = league_record
            log.info(
                "League %s done: ok=%s missing=%s failed=%s rows=%s",
                code, league_record["ok_count"], league_record["missing_count"],
                league_record["failed_count"], league_record["rows"],
            )
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"main loop crashed: {exc}")
        log.exception("fetch_league_data main loop crashed: %s", exc)

    if all_dfs:
        df = pd.concat(all_dfs, ignore_index=True, sort=False)
        for col in schemas.LEAGUE_SCHEMA:
            if col not in df.columns:
                df[col] = np.nan
        df = df[schemas.LEAGUE_SCHEMA]
    else:
        df = pd.DataFrame(columns=schemas.LEAGUE_SCHEMA)

    # Field coverage.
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
        io_utils.write_csv_atomic(df, config.LEAGUE_CSV)
    except Exception as exc:  # noqa: BLE001
        summary["errors"].append(f"write_csv failed: {exc}")
        log.error("write league_matches.csv failed: %s", exc)

    try:
        io_utils.save_summary(config.LEAGUE_SUMMARY_JSON, summary)
    except Exception as exc:  # noqa: BLE001
        log.error("write league summary failed: %s", exc)

    log.info(
        "fetch_league_data done: rows=%s ok_seasons=%s missing=%s failed=%s",
        summary["totals"]["rows"],
        summary["totals"]["seasons_ok"],
        summary["totals"]["seasons_missing"],
        summary["totals"]["seasons_failed"],
    )
    return summary


if __name__ == "__main__":
    main()
