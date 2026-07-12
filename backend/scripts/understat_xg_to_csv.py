"""把 Understat xG(extended_xg.csv)反向 join 回 all_matches.csv。

连接键:(league_code, season, match_date, home_team, away_team)
输出:更新 all_matches.csv 的 home_xg / away_xg 列(只 fillna,保留已有值)
进度:用 tqdm 显示每步耗时(用户曾要求"看得到进度")。

用法:
    python backend/scripts/understat_xg_to_csv.py
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import pandas as pd
from tqdm import tqdm

_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent
for _p in (_SCRIPT_DIR, _PARENT_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

if __package__ in (None, ""):
    from scripts import config, io_utils, team_normalizer  # type: ignore  # noqa: E402
else:
    from . import config, io_utils, team_normalizer  # noqa: E402

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("understat_xg_to_csv")

# extended_xg.csv 用的是 soccerdata_id(ENG-Premier League 等),
# all_matches.csv 用的是 league_code(E0 / SP1 / I1 / D1 / F1)。
# 用 config.SOCCERDATA_LEAGUES 做权威映射。
_SOCCERDATA_TO_CODE: dict[str, str] = {
    lg["soccerdata_id"]: lg["code"] for lg in config.SOCCERDATA_LEAGUES
}


def _load_understat() -> pd.DataFrame:
    p = config.EXTENDED_XG_CSV
    df = io_utils.read_csv_robust(p)
    if df is None or df.empty:
        raise SystemExit(f"extended_xg.csv empty or missing: {p}")
    # 关键字段预处理
    df["league_code"] = df["league"].map(_SOCCERDATA_TO_CODE)
    df["match_date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    # Understat 的 season 是 int 编码:1718 → "2017-2018", 2526 → "2025-2026"
    def _season_label(y: int) -> str:
        if y < 1700:
            return str(y)
        start = 2000 + (y // 100)
        end = 2000 + (y % 100)
        return f"{start}-{end}"

    df["season"] = df["season"].astype(int).map(_season_label)
    df["home_xg_u"] = pd.to_numeric(df["home_xg"], errors="coerce")
    df["away_xg_u"] = pd.to_numeric(df["away_xg"], errors="coerce")
    # 用 team_normalizer 规范化队名,跨数据源一致(Inter ↔ Inter Milan 等)
    df["home_team_norm"] = df["home_team"].astype(str).map(
        lambda s: team_normalizer.normalize_team_name(s) or s
    )
    df["away_team_norm"] = df["away_team"].astype(str).map(
        lambda s: team_normalizer.normalize_team_name(s) or s
    )
    log.info("Understat loaded: %d rows × %d cols", len(df), len(df.columns))
    return df


def _build_xg_lookup(under: pd.DataFrame) -> pd.DataFrame:
    """按 (league_code, season, match_date, home_team_norm, away_team_norm) 取唯一一行。"""
    key = ["league_code", "season", "match_date", "home_team_norm", "away_team_norm"]
    sub = (
        under[key + ["home_xg_u", "away_xg_u"]]
        .dropna(subset=key)
        .drop_duplicates(key, keep="last")
    )
    log.info("XG lookup table: %d unique match keys", len(sub))
    return sub


def _normalize_all_matches(df: pd.DataFrame) -> pd.DataFrame:
    """统一 all_matches 的连接键格式 + 队名规范化。"""
    df = df.copy()
    # match_date 优先、date 兜底(与 elo_to_csv.py / clean_data.py 一致)
    df["_join_date"] = df["match_date"].where(
        df["match_date"].notna(), df["date"]
    )
    df["_join_date"] = pd.to_datetime(df["_join_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["_join_season"] = df["season"].astype(str)
    df["home_team_norm"] = df["home_team"].astype(str).map(
        lambda s: team_normalizer.normalize_team_name(s) or s
    )
    df["away_team_norm"] = df["away_team"].astype(str).map(
        lambda s: team_normalizer.normalize_team_name(s) or s
    )
    return df


def main() -> int:
    t_total = time.time()
    log.info("=== understat_xg_to_csv starting ===")

    with tqdm(total=4, desc="xG merge", unit="step") as bar:
        # Step 1: 读 Understat
        bar.set_postfix(step="load understat")
        under = _load_understat()
        bar.update(1)
        time.sleep(0.05)

        # Step 2: 建查找表
        bar.set_postfix(step="build lookup")
        lookup = _build_xg_lookup(under)
        bar.update(1)
        time.sleep(0.05)

        # Step 3: 读 all_matches
        bar.set_postfix(step="load all_matches")
        csv_path = config.ALL_MATCHES_CSV
        if not csv_path.exists():
            log.error("all_matches.csv not found: %s", csv_path)
            return 1
        df = io_utils.read_csv_robust(csv_path)
        if df is None or df.empty:
            log.error("all_matches.csv empty")
            return 1
        df = _normalize_all_matches(df)
        log.info("all_matches.csv: %d rows", len(df))
        bar.update(1)
        time.sleep(0.05)

        # Step 4: 合并
        bar.set_postfix(step="merge xG")
        if "home_xg" not in df.columns:
            df["home_xg"] = pd.NA
        if "away_xg" not in df.columns:
            df["away_xg"] = pd.NA
        before_h = df["home_xg"].notna().sum()
        before_a = df["away_xg"].notna().sum()
        log.info("before: home_xg %d non-null, away_xg %d non-null", before_h, before_a)

        # 注意:lookup 表里也叫 match_date / season,与 left 同名会触发 _x/__y 后缀
        # 这里 left 表的同名列才是权威值,需要先把 right 的同名列重命名
        lookup_renamed = lookup.rename(columns={
            "season": "_u_season",
            "match_date": "_u_date",
            "home_xg_u": "_h_xg_new",
            "away_xg_u": "_a_xg_new",
        })
        merged = df.merge(
            lookup_renamed,
            left_on=["league_code", "_join_season", "_join_date", "home_team_norm", "away_team_norm"],
            right_on=["league_code", "_u_season", "_u_date", "home_team_norm", "away_team_norm"],
            how="left",
        )
        # left 权威列(season / match_date)保留不动;只取 right 的 xG 新值
        merged["home_xg"] = merged["home_xg"].fillna(merged.pop("_h_xg_new"))
        merged["away_xg"] = merged["away_xg"].fillna(merged.pop("_a_xg_new"))
        # 清理 merge 临时列(必须全部 drop,否则下次跑 fix_all_matches 又会多列)
        drop_cols = [
            "_join_date", "_join_season", "_u_season", "_u_date",
            "home_team_norm", "away_team_norm",
        ]
        for c in drop_cols:
            if c in merged.columns:
                merged = merged.drop(columns=[c])

        after_h = merged["home_xg"].notna().sum()
        after_a = merged["away_xg"].notna().sum()
        log.info(
            "after:  home_xg %d non-null (+%d); away_xg %d non-null (+%d)",
            after_h, after_h - before_h, after_a, after_a - before_a,
        )
        bar.update(1)
        time.sleep(0.05)

    io_utils.ensure_dir(csv_path.parent)
    merged.to_csv(csv_path, index=False, encoding="utf-8-sig")
    log.info(
        "Wrote %s (%d rows, %d cols) in %.1fs",
        csv_path, len(merged), len(merged.columns), time.time() - t_total,
    )
    log.info("=== understat_xg_to_csv done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
