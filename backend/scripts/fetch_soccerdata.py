"""Fetch extended football data via the `soccerdata` library.

Sources (each is opt-in via env flag in config.py):
  - FBref          → team match stats (含 xG)  [default ON]
  - ClubElo        → historical Elo ratings    [default ON]
  - Transfermarkt  → player injuries            [default OFF; needs Selenium]

Outputs (all UTF-8 with BOM):
  - data/processed/extended_matches.csv
  - data/processed/extended_elo.csv
  - data/processed/extended_injuries.csv

Design constraints (consistent with project README):
  - Missing data → empty CSV or NaN. Never invent.
  - Each source runs in its own try/except — a failure in one does NOT
    abort the others.
  - 缓存放在 config.SOCCERDATA_CACHE_DIR（默认 data/raw/soccerdata_cache/），
    不污染用户主目录，不进 git（已在 .gitignore 中排除）。

Usage:
    python backend/scripts/fetch_soccerdata.py
    python backend/scripts/fetch_soccerdata.py --source fbref
    python backend/scripts/fetch_soccerdata.py --source fbref,clubelo
    SOCCERDATA_ENABLE_TRANSFERMARKT=1 python backend/scripts/fetch_soccerdata.py
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import Callable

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
log = logging.getLogger("fetch_soccerdata")


# ---------------------------------------------------------------------------
# Per-source fetchers — each returns a DataFrame; never raises on data issues.
# ---------------------------------------------------------------------------
def fetch_fbref_schedule() -> pd.DataFrame:
    """从 FBref 拉取 schedule（无 xG，但有完整 home/away/score/date/round）。

    soccerdata 1.9 的 `read_team_match_stats(stat_type="shooting")` 不含 xG。
    schedule 同样不含 xG。xG 见 `fetch_understat_xg()`。
    按 (league, season) 逐个调用，避免一次拉全量 45 组合被 FBref 风控。
    """
    import soccerdata as sd  # 延迟导入，主流程不依赖

    frames: list[pd.DataFrame] = []
    for lg in config.SOCCERDATA_LEAGUES:
        for season in config.SOCCERDATA_SEASONS:
            t0 = time.time()
            try:
                tmp = sd.FBref(
                    leagues=[lg["soccerdata_id"]],
                    seasons=[season],
                    data_dir=config.SOCCERDATA_CACHE_DIR,
                )
                df = tmp.read_schedule()
                df = df.reset_index()
                frames.append(df)
                log.info(
                    "FBref schedule %s %s: %d rows in %.1fs",
                    lg["soccerdata_id"], season, len(df), time.time() - t0,
                )
            except Exception as exc:  # noqa: BLE001
                log.warning(
                    "FBref schedule %s %s FAILED in %.1fs: %s",
                    lg["soccerdata_id"], season, time.time() - t0, exc,
                )
                continue

    if not frames:
        log.warning("FBref: no schedule data retrieved.")
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    log.info("FBref schedule combined: %d rows × %d cols", len(out), len(out.columns))
    return out


def fetch_understat_xg() -> pd.DataFrame:
    """从 Understat 拉取每场比赛的 xG（公开数据，无需 Key、无风控）。

    Understat 是 soccerdata 官方支持的数据源，覆盖 5 大联赛。
    `read_schedule()` 返回 home/away/date/score + home_xg/away_xg。
    """
    import soccerdata as sd

    frames: list[pd.DataFrame] = []
    for lg in config.SOCCERDATA_LEAGUES:
        for season in config.SOCCERDATA_SEASONS:
            t0 = time.time()
            try:
                tmp = sd.Understat(
                    leagues=[lg["soccerdata_id"]],
                    seasons=[season],
                    data_dir=config.SOCCERDATA_CACHE_DIR,
                )
                df = tmp.read_schedule()
                frames.append(df.reset_index())
                log.info(
                    "Understat %s %s: %d rows in %.1fs",
                    lg["soccerdata_id"], season, len(df), time.time() - t0,
                )
            except Exception as exc:  # noqa: BLE001
                log.warning(
                    "Understat %s %s FAILED in %.1fs: %s",
                    lg["soccerdata_id"], season, time.time() - t0, exc,
                )
                continue

    if not frames:
        log.warning("Understat: no xG data retrieved.")
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    log.info("Understat combined: %d rows × %d cols", len(out), len(out.columns))
    return out


def fetch_clubelo() -> pd.DataFrame:
    """从 ClubElo 拉取球队 ELO 时间序列。

    soccerdata 1.9 的 read_team_history(team=...) 只能查单队；这里直接走其
    底层 API（api.clubelo.com 的 CSV）一次性拿全量。ClubElo CSV 端点
    必须带 ?date=YYYY-MM-DD（不传时返回 0 行），所以这里用今天日期。

    说明：api.clubelo.com 在国内部分网络下被 DNS 污染（解析到 198.18.0.x
    黑洞），requests 默认会 60s 超时。可以通过 .env 里的
    CLUBELO_HTTP_PROXY / CLUBELO_HTTPS_PROXY 指定本地代理（Clash 常见
    http://127.0.0.1:7890）。留空 = 走 requests 默认行为（会读系统
    HTTP_PROXY/HTTPS_PROXY 环境变量）。只对这次请求生效。
    """
    import io
    from datetime import date
    import requests

    today = date.today().isoformat()
    url = f"http://api.clubelo.com/{today}"
    log.info("Downloading ClubElo snapshot from %s ...", url)

    # 按 .env 决定是否走指定代理
    explicit_proxies: dict[str, str] = {}
    if config.CLUBELO_HTTP_PROXY:
        explicit_proxies["http"] = config.CLUBELO_HTTP_PROXY
    if config.CLUBELO_HTTPS_PROXY:
        explicit_proxies["https"] = config.CLUBELO_HTTPS_PROXY

    saved_proxies = {k: os.environ.pop(k, None) for k in
                     ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")}
    try:
        # 优先级：.env 显式代理 > requests 默认（已通过 env 清理避免污染）
        if explicit_proxies:
            log.info("ClubElo using explicit proxy: %s", explicit_proxies)
            resp = requests.get(
                url, timeout=60,
                headers={"User-Agent": "FootballQuantAI/0.1"},
                proxies=explicit_proxies,
            )
        else:
            resp = requests.get(
                url, timeout=60, headers={"User-Agent": "FootballQuantAI/0.1"}
            )
    finally:
        for k, v in saved_proxies.items():
            if v is not None:
                os.environ[k] = v

    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    # 列：Rank, Club, Country, Level, Elo, From, To
    df["fetched_at"] = pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    log.info("ClubElo snapshot @ %s: %d rows, %d cols", today, len(df), len(df.columns))
    return df


def fetch_transfermarkt_injuries() -> pd.DataFrame:
    """从 Transfermarkt 拉取球员伤停。需要 Selenium + 浏览器驱动。"""
    import soccerdata as sd

    tm = sd.Transfermarkt(
        leagues=[lg["soccerdata_id"] for lg in config.SOCCERDATA_LEAGUES],
        seasons=config.SOCCERDATA_SEASONS,
        data_dir=config.SOCCERDATA_CACHE_DIR,
    )
    df = tm.read_player_injuries()
    log.info("Transfermarkt injuries: %d rows, %d cols", len(df), len(df.columns))
    return df.reset_index()


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------
def _save(df: pd.DataFrame, path: Path) -> None:
    io_utils.ensure_dir(path.parent)
    # reset_index 后会有 'index' / 'level_0' 之类的垃圾列，尽量清掉。
    drop = [c for c in df.columns if c in {"index", "level_0"}]
    if drop:
        df = df.drop(columns=drop)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log.info("Wrote %s (%d rows, %d cols)", path, len(df), len(df.columns))


def _safe_run(name: str, fn: Callable[[], pd.DataFrame], path: Path) -> None:
    """Run a single fetcher; on any failure, write an empty CSV + log."""
    log.info("--- source: %s ---", name)
    t0 = time.time()
    try:
        df = fn()
        _save(df, path)
        log.info("source %s OK in %.1fs", name, time.time() - t0)
    except Exception as exc:  # noqa: BLE001
        log.exception("source %s FAILED in %.1fs: %s", name, time.time() - t0, exc)
        # 写一个空 CSV 仍然占位，下游能稳定判断"此源未取到数据"
        _save(pd.DataFrame(), path)


# ---------------------------------------------------------------------------
# CLI / entry
# ---------------------------------------------------------------------------
SOURCE_TABLE: dict[str, tuple[Callable[[], pd.DataFrame], Path, bool]] = {
    # name → (fetcher, output_csv, enabled_by_default)
    "fbref":         (fetch_fbref_schedule,         config.EXTENDED_MATCHES_CSV,  config.SOCCERDATA_ENABLE_FBREF),
    "understat":     (fetch_understat_xg,           config.EXTENDED_XG_CSV,       config.SOCCERDATA_ENABLE_UNDERSTAT),
    "clubelo":       (fetch_clubelo,                config.EXTENDED_ELO_CSV,      config.SOCCERDATA_ENABLE_CLUBELO),
    "transfermarkt": (fetch_transfermarkt_injuries, config.EXTENDED_INJURIES_CSV, config.SOCCERDATA_ENABLE_TRANSFERMARKT),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch extended data via soccerdata.")
    parser.add_argument(
        "--source",
        default=None,
        help="Comma-separated source names to run "
             "(choices: fbref, understat, clubelo, transfermarkt). "
             "Default: run all enabled-by-default sources.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available sources and exit.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    io_utils.ensure_dir(config.SOCCERDATA_CACHE_DIR)
    io_utils.ensure_dir(config.PROCESSED_DIR)

    if args.list:
        for name, (_, _, enabled) in SOURCE_TABLE.items():
            print(f"  {name:<14s} enabled={enabled}")
        return 0

    if args.source:
        wanted = {s.strip().lower() for s in args.source.split(",") if s.strip()}
        unknown = wanted - set(SOURCE_TABLE.keys())
        if unknown:
            log.error("Unknown source(s): %s. Available: %s", unknown, list(SOURCE_TABLE.keys()))
            return 2
        selected = [(n, *SOURCE_TABLE[n]) for n in SOURCE_TABLE if n in wanted]
    else:
        selected = [(n, fn, p, en) for n, (fn, p, en) in SOURCE_TABLE.items() if en]

    if not selected:
        log.warning("No sources selected (all disabled?). Nothing to do.")
        return 0

    log.info("Will run sources: %s", [n for n, *_ in selected])
    t0 = time.time()
    for name, fn, path, _enabled in selected:
        _safe_run(name, fn, path)
    log.info("=== fetch_soccerdata done in %.1fs ===", time.time() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
