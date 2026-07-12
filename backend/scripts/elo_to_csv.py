"""把 SQLite elo_history 表反写回 all_matches.csv,并导出 extended_elo.csv。

设计目标:
1. data/processed/all_matches.csv 的 home_elo / away_elo 列:
   - 优先用 SQLite elo_history 里的 elo_before(时间序列,粒度细)
   - 缺失时保留 CSV 原值(向后兼容)
2. data/processed/extended_elo.csv:
   - 全量时间序列(每个 team × match_date 一行)
   - 列与 fetch_soccerdata.py::fetch_clubelo() 等价,便于替换 ClubElo
   - 列:Rank, Club, Country, Level, Elo, From, To, fetched_at
     → 这里改用:competition, team, match_date, opponent, is_home,
                 elo, decay_elo, fetched_at
3. 写出 UTF-8 BOM,与项目其它 processed CSV 一致(io_utils.write_csv)。

用法:
    python backend/scripts/elo_to_csv.py
"""
from __future__ import annotations

import io
import logging
import sys
from pathlib import Path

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
log = logging.getLogger("elo_to_csv")


def _load_elo_history() -> pd.DataFrame:
    """从 SQLite elo_history 表读全量,只保留主键 + elo 列。"""
    import sqlite3
    con = sqlite3.connect(str(config.DB_PATH))
    try:
        df = pd.read_sql_query(
            "SELECT competition, team, match_date, opponent, is_home, "
            "elo_before, decay_elo_before "
            "FROM elo_history",
            con,
        )
    finally:
        con.close()
    log.info("elo_history loaded: %d rows × %d cols", len(df), len(df.columns))
    return df


def _backfill_all_matches(elo: pd.DataFrame) -> None:
    """把 elo_before 反向 join 回 all_matches.csv 的 home_elo/away_elo。"""
    csv_path: Path = config.ALL_MATCHES_CSV
    if not csv_path.exists():
        log.warning("all_matches.csv not found at %s; skip backfill.", csv_path)
        return

    df = io_utils.read_csv_robust(csv_path)
    if df is None or df.empty:
        log.warning("all_matches.csv empty; skip backfill.")
        return

    # 主队 / 客队 ELO 查表(每个队一天可能多场,先 groupby 取当天首场,够用)
    home_pick = (
        elo[elo["is_home"] == 1]
        .sort_values(["team", "match_date"])
        .drop_duplicates(["team", "match_date"], keep="last")
        .set_index(["team", "match_date"])["elo_before"]
    )
    away_pick = (
        elo[elo["is_home"] == 0]
        .sort_values(["team", "match_date"])
        .drop_duplicates(["team", "match_date"], keep="last")
        .set_index(["team", "match_date"])["elo_before"]
    )

    # 比赛日期统一键:clean_data.py 用的策略是 match_date 优先、date 兜底
    df["_match_date"] = df["match_date"].where(
        df["match_date"].notna(), df["date"]
    ).astype(str).str[:10]
    # 处理空字符串(联赛数据里 date 列常是空,但 match_date 应该够用)
    df.loc[df["_match_date"].isin(["nan", "NaT", "None", ""]), "_match_date"] = pd.NA
    log.info("all_matches.csv: %d rows, joining ELO on (team, match_date)", len(df))
    if "home_elo" not in df.columns:
        df["home_elo"] = pd.NA
    if "away_elo" not in df.columns:
        df["away_elo"] = pd.NA

    before_h = df["home_elo"].notna().sum()
    before_a = df["away_elo"].notna().sum()

    # 用 set_index + reindex 替代 merge,避免列名冲突
    h_keyed = df.set_index(["home_team", "_match_date"]).index
    a_keyed = df.set_index(["away_team", "_match_date"]).index
    h_new = home_pick.reindex(h_keyed).to_numpy()
    a_new = away_pick.reindex(a_keyed).to_numpy()
    df["_h_new"] = h_new
    df["_a_new"] = a_new
    df["home_elo"] = df["home_elo"].fillna(df["_h_new"])
    df["away_elo"] = df["away_elo"].fillna(df["_a_new"])
    df = df.drop(columns=["_match_date", "_h_new", "_a_new"])

    after_h = df["home_elo"].notna().sum()
    after_a = df["away_elo"].notna().sum()
    log.info(
        "ELO backfill: home_elo %d → %d (+%d); away_elo %d → %d (+%d)",
        before_h, after_h, after_h - before_h,
        before_a, after_a, after_a - before_a,
    )

    io_utils.ensure_dir(csv_path.parent)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", csv_path, len(df), len(df.columns))


def _export_extended_elo(elo: pd.DataFrame) -> None:
    """导出 data/processed/extended_elo.csv(全量时间序列,替代 ClubElo 抓取)。"""
    out: Path = config.EXTENDED_ELO_CSV
    io_utils.ensure_dir(out.parent)

    # schema:与 fetch_clubelo() 输出兼容,便于外部调用方平滑切换
    # ClubElo 原始列:Rank, Club, Country, Level, Elo, From, To
    # 本地产物多一列 fetched_at;Rank / Level 用 NULL(本地无此维度)
    ts = pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    df = elo.rename(columns={
        "team": "Club",
        "match_date": "Date",
        "elo_before": "Elo",
        "decay_elo_before": "DecayElo",
    }).copy()
    df["Rank"] = pd.NA
    df["Country"] = pd.NA
    df["Level"] = pd.NA
    df["From"] = df["Date"]
    df["To"] = df["Date"]
    df["Source"] = "local_decay_elo"
    df["fetched_at"] = ts
    df = df[[
        "Rank", "Club", "Country", "Level", "Elo", "DecayElo",
        "From", "To", "Date", "opponent", "is_home",
        "competition", "Source", "fetched_at",
    ]].rename(columns={"opponent": "Opponent", "is_home": "IsHome"})

    df.to_csv(out, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", out, len(df), len(df.columns))


def main() -> int:
    log.info("=== elo_to_csv starting ===")
    elo = _load_elo_history()
    if elo.empty:
        log.warning("elo_history is empty; nothing to export.")
        return 0
    _backfill_all_matches(elo)
    _export_extended_elo(elo)
    log.info("=== elo_to_csv done ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
