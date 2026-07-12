"""修复 all_matches.csv 被 elo_to_csv.py 写坏的列结构。

问题:
- season 列被 drop 时误删,只剩 tournament_year(联赛全 NaN)
- match_date 列被 merge 改名为 match_date_x,还多了 match_date_y
- 修复后:match_date 恢复,新增 match_date(从 match_date_x 还原),重建 season

用法:
    python backend/scripts/fix_all_matches_columns.py
"""
from __future__ import annotations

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
log = logging.getLogger("fix_all_matches_columns")


def _infer_season(date_str: str) -> str | None:
    """从 YYYY-MM-DD 推断 season(欧洲跨年制)。

    - 8-12 月开赛:season = YYYY-(YYYY+1)
    - 1-7 月:season = (YYYY-1)-YYYY
    """
    try:
        d = pd.to_datetime(date_str, errors="raise")
    except Exception:
        return None
    y, m = d.year, d.month
    if m >= 8:
        return f"{y}-{y + 1}"
    else:
        return f"{y - 1}-{y}"


def main() -> int:
    csv_path: Path = config.ALL_MATCHES_CSV
    log.info("loading %s ...", csv_path)
    df = io_utils.read_csv_robust(csv_path)
    if df is None or df.empty:
        log.error("all_matches.csv empty")
        return 1
    log.info("loaded: %d rows × %d cols", len(df), len(df.columns))
    log.info("current cols: %s", list(df.columns))

    fixes: list[str] = []

    # 1) 还原 match_date 列(match_date_x 是 elo join 时被改名的 match_date)
    if "match_date" not in df.columns and "match_date_x" in df.columns:
        df["match_date"] = df["match_date_x"]
        fixes.append("restored match_date from match_date_x")
    # 删掉残留的 _x / _y 副本
    for c in ("match_date_x", "match_date_y"):
        if c in df.columns:
            df = df.drop(columns=[c])
            fixes.append(f"dropped {c}")

    # 2) 重建 season 列
    if "season" not in df.columns:
        # World Cup 的 tournament_year 是 1930/1934/.../2022 这种单年,season 写成 str(year)
        # 联赛用 date / match_date 推 YYYY-YYYY
        # 优先顺序:match_date > date
        date_src = df["match_date"].where(df["match_date"].notna(), df["date"])
        season = date_src.astype(str).map(_infer_season)
        # World Cup 类:用 tournament_year 兜底
        wc_mask = df["competition"] == "World Cup"
        if wc_mask.any():
            ty = df.loc[wc_mask, "tournament_year"]
            season.loc[wc_mask] = ty.dropna().astype("Int64").astype(str)
        df["season"] = season
        fixes.append("rebuilt season column")
        log.info(
            "season fill: %d non-null / %d total",
            df["season"].notna().sum(), len(df),
        )

    # 3) 列顺序稳定(把关键列挪到前面)
    head = [
        "competition", "league_code", "season", "tournament_year", "round",
        "date", "match_date", "home_team", "away_team",
        "home_score", "away_score", "full_time_result",
        "home_xg", "away_xg", "home_odds", "draw_odds", "away_odds",
        "stadium", "city", "country", "source", "data_quality",
        "home_elo", "away_elo",
    ]
    head = [c for c in head if c in df.columns]
    rest = [c for c in df.columns if c not in head]
    df = df[head + rest]

    log.info("applied fixes: %s", fixes)
    log.info("new cols: %s", list(df.columns))

    io_utils.ensure_dir(csv_path.parent)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", csv_path, len(df), len(df.columns))
    return 0


if __name__ == "__main__":
    sys.exit(main())
