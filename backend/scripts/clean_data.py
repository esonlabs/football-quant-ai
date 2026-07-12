"""Unify, clean, and de-duplicate the two processed CSVs.

Inputs (best-effort — missing files yield a clear ERROR but do not crash):
  - data/processed/worldcup_matches.csv
  - data/processed/league_matches.csv

Output:
  - data/processed/all_matches.csv (unified schema, de-duplicated)

Operations
----------
1. Union the column sets of both DataFrames. Missing columns are added
   as NaN. Both CSVs use UTF-8 with BOM.
2. Normalise team names with `team_normalizer.normalize_team_name`.
3. Coerce numeric fields; coerce dates to ISO 8601 (`%Y-%m-%d`).
4. Derive `full_time_result` from scores when missing.
5. Drop exact duplicates on the natural key
   (competition, season, date, home_team, away_team).
6. Sort by date.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils, schemas, team_normalizer  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, schemas, team_normalizer  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("clean_data")


NUMERIC_COLUMNS: list[str] = [
    "home_score", "away_score",
    "half_time_home_score", "half_time_away_score",
    "home_shots", "away_shots",
    "home_shots_on_target", "away_shots_on_target",
    "home_corners", "away_corners",
    "home_fouls", "away_fouls",
    "home_yellow_cards", "away_yellow_cards",
    "home_red_cards", "away_red_cards",
    "home_xg", "away_xg",
    "home_odds", "draw_odds", "away_odds",
    "tournament_year",
]


def _coerce_numeric(df: pd.DataFrame) -> pd.DataFrame:
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _coerce_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Coerce both `date` (worldcup) and `match_date` (leagues) to ISO."""
    for col in ("date", "match_date"):
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce")
            df[col] = parsed.dt.strftime("%Y-%m-%d")
            # Where parsing failed, keep as None.
            df.loc[parsed.isna() & df[col].notna(), col] = None
    return df


def _derive_ftr(df: pd.DataFrame) -> pd.DataFrame:
    """Derive full_time_result from scores where missing."""
    if "full_time_result" not in df.columns:
        df["full_time_result"] = ""
    if "home_score" in df.columns and "away_score" in df.columns:
        mask = (df["full_time_result"].isna() | (df["full_time_result"] == "")) & df["home_score"].notna() & df["away_score"].notna()
        if mask.any():
            hs = df.loc[mask, "home_score"]
            as_ = df.loc[mask, "away_score"]
            derived = np.where(hs > as_, "H", np.where(hs < as_, "A", "D"))
            df.loc[mask, "full_time_result"] = derived
    return df


def _normalise_teams(df: pd.DataFrame) -> pd.DataFrame:
    for col in ("home_team", "away_team"):
        if col in df.columns:
            df[col] = df[col].map(team_normalizer.normalize_team_name)
    return df


def _safe_read(path: Path) -> Optional[pd.DataFrame]:
    if not path.exists():
        log.warning("Input file missing: %s", path)
        return None
    return io_utils.read_csv_robust(path)


def _merge_fbref_xg(df: pd.DataFrame) -> pd.DataFrame:
    """用 extended_matches.csv 把 home_xg / away_xg 写回 matches 行。

    策略：把 FBref 的“team / date / xG”两段（home 视角、away 视角）分别 merge
    到主表上。任何一步失败都打 warning 然后原样返回。
    """
    path = config.EXTENDED_MATCHES_CSV
    if not path.exists():
        log.info("extended_matches.csv not present; skip xG merge.")
        return df
    try:
        ext = io_utils.read_csv_robust(path)
    except Exception as exc:  # noqa: BLE001
        log.warning("Failed to read %s: %s; skip xG merge.", path, exc)
        return df
    if ext is None or ext.empty:
        log.info("extended_matches.csv is empty; skip xG merge.")
        return df

    # 候选列名（soccerdata 不同版本可能略有差异）
    name_col = next((c for c in ext.columns if c in ("team", "team_name", "squad")), None)
    date_col = next((c for c in ext.columns if c in ("date", "match_date")), None)
    xg_col   = next((c for c in ext.columns if c in ("xG", "xg", "xG_for")), None)
    venue_col = next((c for c in ext.columns if c in ("venue", "side", "home_away")), None)

    if not (name_col and date_col and xg_col and venue_col):
        log.warning(
            "extended_matches.csv missing expected columns "
            "(have: %s); skip xG merge.", list(ext.columns)[:20]
        )
        return df

    # 拆 home / away 两段
    is_home = ext[venue_col].astype(str).str.lower().str.startswith(("home", "h"))
    is_away = ext[venue_col].astype(str).str.lower().str.startswith(("away", "a"))
    home = ext.loc[is_home, [date_col, name_col, xg_col]].rename(
        columns={name_col: "home_team", date_col: "_xg_date", xg_col: "home_xg"}
    )
    away = ext.loc[is_away, [date_col, name_col, xg_col]].rename(
        columns={name_col: "away_team", date_col: "_xg_date", xg_col: "away_xg"}
    )

    # 主表准备一个统一的 date key
    df = df.copy()
    df["_xg_date"] = df["match_date"].where(df["match_date"].notna(), df["date"])

    # left join —— 没匹配上的保留原值
    before_h = df["home_xg"].notna().sum() if "home_xg" in df.columns else 0
    before_a = df["away_xg"].notna().sum() if "away_xg" in df.columns else 0
    if "home_xg" not in df.columns:
        df["home_xg"] = np.nan
    if "away_xg" not in df.columns:
        df["away_xg"] = np.nan

    df = df.merge(home, on=["_xg_date", "home_team"], how="left", suffixes=("", "_fbref"))
    df["home_xg"] = df["home_xg"].fillna(df.pop("home_xg_fbref"))
    df = df.merge(away, on=["_xg_date", "away_team"], how="left", suffixes=("", "_fbref"))
    df["away_xg"] = df["away_xg"].fillna(df.pop("away_xg_fbref"))

    df = df.drop(columns=["_xg_date"])
    after_h = df["home_xg"].notna().sum()
    after_a = df["away_xg"].notna().sum()
    log.info(
        "FBref xG merge: home_xg %d → %d non-null; away_xg %d → %d non-null",
        before_h, after_h, before_a, after_a,
    )
    return df


def _merge_clubelo_elo(df: pd.DataFrame) -> pd.DataFrame:
    """用 extended_elo.csv 把 home_elo / away_elo 写回 matches 行。

    ClubElo CSV 列：Rank, Club, Country, Level, Elo, From, To, fetched_at
    join key 候选：team_normalizer.normalize_team_name(主表 home_team) == Club
    Country 作为弱约束（同名不同国家的队会拿到同一条 ELO，但概率低；
    一旦主表加了 country 列，就可加 'ENG' 之类缩写到 fallback）。

    任何一步失败都打 warning 然后原样返回，绝不污染主流程。
    """
    path = config.EXTENDED_ELO_CSV
    if not path.exists():
        log.info("extended_elo.csv not present; skip ELO merge.")
        return df
    try:
        elo_df = io_utils.read_csv_robust(path)
    except Exception as exc:  # noqa: BLE001
        log.warning("Failed to read %s: %s; skip ELO merge.", path, exc)
        return df
    if elo_df is None or elo_df.empty:
        log.info("extended_elo.csv is empty; skip ELO merge.")
        return df
    if "Club" not in elo_df.columns or "Elo" not in elo_df.columns:
        log.warning(
            "extended_elo.csv missing 'Club'/'Elo' (have: %s); skip.",
            list(elo_df.columns)[:10],
        )
        return df

    # 归一化两边队名；用现有 team_normalizer 保持一致
    try:
        from scripts.team_normalizer import normalize_team_name  # type: ignore
        norm = lambda s: normalize_team_name(str(s)) if s else ""  # noqa: E731
    except Exception:  # noqa: BLE001
        norm = lambda s: str(s).strip().lower() if s else ""  # noqa: E731

    elo_df = elo_df.copy()
    elo_df["_norm"] = elo_df["Club"].map(norm)
    elo_df["_elo"] = pd.to_numeric(elo_df["Elo"], errors="coerce")
    # 同名行取最大 ELO（防御性，避免重复行）
    elo_lookup = (
        elo_df.dropna(subset=["_norm"])
        .dropna(subset=["_elo"])
        .groupby("_norm", as_index=False)["_elo"]
        .max()
    )
    log.info("ELO lookup table: %d unique teams", len(elo_lookup))

    df = df.copy()
    if "home_elo" not in df.columns:
        df["home_elo"] = np.nan
    if "away_elo" not in df.columns:
        df["away_elo"] = np.nan

    df["_h_norm"] = df["home_team"].map(norm)
    df["_a_norm"] = df["away_team"].map(norm)
    before_h = df["home_elo"].notna().sum()
    before_a = df["away_elo"].notna().sum()
    df = df.merge(
        elo_lookup.rename(columns={"_norm": "_h_norm", "_elo": "home_elo"}),
        on="_h_norm", how="left", suffixes=("", "_elo"),
    )
    df["home_elo"] = df["home_elo"].fillna(df.pop("home_elo_elo"))
    df = df.merge(
        elo_lookup.rename(columns={"_norm": "_a_norm", "_elo": "away_elo"}),
        on="_a_norm", how="left", suffixes=("", "_elo"),
    )
    df["away_elo"] = df["away_elo"].fillna(df.pop("away_elo_elo"))
    df = df.drop(columns=["_h_norm", "_a_norm"])

    after_h = df["home_elo"].notna().sum()
    after_a = df["away_elo"].notna().sum()
    log.info(
        "ClubElo merge: home_elo %d → %d non-null; away_elo %d → %d non-null",
        before_h, after_h, before_a, after_a,
    )
    return df


def main() -> dict[str, int]:
    log.info("=== clean_data starting ===")
    io_utils.ensure_dir(config.PROCESSED_DIR)

    stats = {"wc_rows": 0, "lg_rows": 0, "merged_rows": 0, "deduped_rows": 0, "written_rows": 0}

    wc = _safe_read(config.WORLDCUP_CSV)
    if wc is not None:
        # Add any columns from STANDARD_MATCH_SCHEMA that the worldcup CSV
        # doesn't have (it will be missing league-only columns).
        for col in schemas.STANDARD_MATCH_SCHEMA:
            if col not in wc.columns:
                wc[col] = np.nan
        stats["wc_rows"] = len(wc)
        log.info("World Cup rows: %s", len(wc))

    lg = _safe_read(config.LEAGUE_CSV)
    if lg is not None:
        for col in schemas.STANDARD_MATCH_SCHEMA:
            if col not in lg.columns:
                lg[col] = np.nan
        stats["lg_rows"] = len(lg)
        log.info("League rows: %s", len(lg))

    parts = [d for d in (wc, lg) if d is not None and not d.empty]
    if not parts:
        log.error("No input data; writing empty all_matches.csv")
        empty = pd.DataFrame(columns=schemas.STANDARD_MATCH_SCHEMA)
        io_utils.write_csv_atomic(empty, config.ALL_MATCHES_CSV)
        return stats

    merged = pd.concat(parts, ignore_index=True, sort=False)
    # Ensure union of columns.
    for col in schemas.STANDARD_MATCH_SCHEMA:
        if col not in merged.columns:
            merged[col] = np.nan
    merged = merged[schemas.STANDARD_MATCH_SCHEMA]
    stats["merged_rows"] = len(merged)
    log.info("Merged rows: %s", len(merged))

    merged = _coerce_numeric(merged)
    merged = _coerce_dates(merged)
    merged = _normalise_teams(merged)
    merged = _derive_ftr(merged)
    merged = _merge_fbref_xg(merged)
    merged = _merge_clubelo_elo(merged)

    # De-duplicate on natural key. Use a single "match_date" key after
    # we collapse worldcup "date" / league "match_date" into a unified
    # `match_date` column? No — keep both, but use whichever is populated
    # for dedup.
    date_col = merged["match_date"].where(merged["match_date"].notna(), merged["date"])
    key_df = pd.DataFrame({
        "competition": merged["competition"],
        "season": merged["season"],
        "date": date_col,
        "home_team": merged["home_team"],
        "away_team": merged["away_team"],
    })
    before = len(merged)
    # Sort so "complete" rows come before "scheduled_no_result" / null rows,
    # ensuring that when we keep="first", we retain the row with actual scores.
    _quality_rank = {"complete": 0, "partial": 1}
    _quality_order = (
        merged["data_quality"]
        .map(_quality_rank)
        .fillna(99)
        .astype(int)
    )
    merged = merged.assign(_qrank=_quality_order)
    key_df = key_df.assign(_qrank=_quality_order)
    # Stable-sort by quality so complete rows float to top within each key group.
    _sort_idx = key_df.sort_values("_qrank", kind="stable").index
    merged = merged.loc[_sort_idx]
    key_df = key_df.loc[_sort_idx]
    mask_dup = key_df.duplicated(subset=["competition", "season", "date", "home_team", "away_team"], keep="first")
    merged = merged.loc[~mask_dup].drop(columns=["_qrank"]).reset_index(drop=True)
    stats["deduped_rows"] = len(merged)
    if before != len(merged):
        log.info("Dropped %s duplicate rows", before - len(merged))


    # Sort by best-available date.
    sort_key = merged["match_date"].where(merged["match_date"].notna(), merged["date"])
    merged = merged.assign(_sort_key=sort_key).sort_values("_sort_key", kind="stable").drop(columns=["_sort_key"]).reset_index(drop=True)

    io_utils.write_csv_atomic(merged, config.ALL_MATCHES_CSV)
    stats["written_rows"] = len(merged)
    log.info("clean_data done: %s rows written", len(merged))
    return stats


if __name__ == "__main__":
    main()
