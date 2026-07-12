"""从已缓存的 FBref schedule HTML 中解析出 schedule,合并写到 extended_matches.csv。

适用场景:FBref 抓取中途被风控中断,HTML 已经落盘但最终 CSV 没生成。
本脚本扫 data/raw/soccerdata_cache/schedule_*.html,提取出 schedule 表,
按 (league, season) 标识合并,写出 UTF-8 BOM。

用法:
    python backend/scripts/fbref_cache_to_csv.py
"""
from __future__ import annotations

import logging
import re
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
log = logging.getLogger("fbref_cache_to_csv")

# 缓存目录里 schedule 文件的命名:schedule_<soccerdata_id>_<YYZZ>.html
# 例:schedule_ENG-Premier League_1718.html
_SCHEDULE_RE = re.compile(
    r"^schedule_(?P<league>[A-Z]{3}-[A-Za-z ]+)_(?P<season>\d{4})\.html$"
)

# soccerdata_id → 项目用 league code 的映射(与 config.SOCCERDATA_LEAGUES 一致)
_LEAGUE_CODE_MAP: dict[str, str] = {lg["soccerdata_id"]: lg["code"] for lg in config.SOCCERDATA_LEAGUES}


def _extract_schedule_table(html_path: Path) -> pd.DataFrame | None:
    """从单个 schedule HTML 提取 schedule 表(Wk+Home+Away+Score 的那个)。"""
    try:
        tables = pd.read_html(str(html_path))
    except Exception as exc:  # noqa: BLE001
        log.warning("parse failed: %s — %s", html_path.name, exc)
        return None
    for t in tables:
        cols = [str(c) for c in t.columns]
        # schedule 表的特征:Wk 列 + Home/Away + Score
        has_wk = any("Wk" == c or c.startswith("Wk ") for c in cols)
        has_home_away = "Home" in cols and "Away" in cols
        if has_wk and has_home_away:
            return t
    log.warning("no schedule table found in %s", html_path.name)
    return None


def _season_yyzz_to_label(yyzz: str) -> str:
    """'1718' -> '2017-2018'。"""
    if len(yyzz) == 4 and yyzz.isdigit():
        return f"20{yyzz[:2]}-20{yyzz[2:]}"
    return yyzz


def main() -> int:
    cache = config.SOCCERDATA_CACHE_DIR
    if not cache.exists():
        log.error("cache dir not found: %s", cache)
        return 1

    files = sorted(p for p in cache.iterdir() if _SCHEDULE_RE.match(p.name))
    log.info("found %d schedule HTML files in %s", len(files), cache)
    if not files:
        log.warning("nothing to do.")
        return 0

    frames: list[pd.DataFrame] = []
    by_league: dict[str, int] = {}
    for f in files:
        m = _SCHEDULE_RE.match(f.name)
        assert m is not None
        league_id = m.group("league")
        season_yyzz = m.group("season")
        season_label = _season_yyzz_to_label(season_yyzz)
        league_code = _LEAGUE_CODE_MAP.get(league_id, league_id)

        df = _extract_schedule_table(f)
        if df is None or df.empty:
            log.warning("  %s: skip (empty / no table)", f.name)
            continue

        df = df.copy()
        df["league"] = league_id
        df["league_code"] = league_code
        df["season"] = season_label
        df["season_yyzz"] = season_yyzz
        df["source_file"] = f.name
        frames.append(df)
        by_league[league_id] = by_league.get(league_id, 0) + 1
        log.info("  %s: %d rows", f.name, len(df))

    if not frames:
        log.warning("no usable schedule tables found.")
        return 0

    out_df = pd.concat(frames, ignore_index=True)
    log.info(
        "merged: %d rows × %d cols (leagues: %s)",
        len(out_df), len(out_df.columns),
        {k: v for k, v in by_league.items()},
    )

    out_path: Path = config.EXTENDED_MATCHES_CSV
    io_utils.ensure_dir(out_path.parent)
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", out_path, len(out_df), len(out_df.columns))

    # 顺手打印一下 league / season 矩阵,跟 all_matches / Understat 互相对照
    pivot = out_df.groupby(["league", "season"]).size().unstack(fill_value=0)
    log.info("rows per (league, season):\n%s", pivot.to_string())

    return 0


if __name__ == "__main__":
    sys.exit(main())
