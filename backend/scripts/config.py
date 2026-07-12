"""Football Quant AI - project configuration.

All paths, league codes, season ranges, and the odds column priority chain
live here. Other modules import from this single source of truth.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2].resolve()
# __file__ = .../football-quant-ai/backend/scripts/config.py
# parents[0] = scripts, parents[1] = backend, parents[2] = football-quant-ai
# We deliberately do NOT ascend past project root.

# ---------------------------------------------------------------------------
# .env 加载：把项目根的 .env 注入到 os.environ，让所有 os.environ.get(...)
# 自动看到 .env 里的值。已经存在的 shell 环境变量不会被覆盖（override=False）。
# 找不到 .env 时安静地跳过，不影响脚本在生产/CI 环境下用环境变量直接运行。
# ---------------------------------------------------------------------------
try:
    from dotenv import load_dotenv  # python-dotenv 在 backend/.venv 中已安装
    _env_path = PROJECT_ROOT / ".env"
    if _env_path.exists():
        load_dotenv(_env_path, override=False)
except ImportError:
    pass

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"
RAW_WORLDCUP_DIR: Path = RAW_DIR / "worldcup"
RAW_LEAGUE_DIR: Path = RAW_DIR / "football-data"
DB_PATH: Path = DATA_DIR / "football_quant_ai.sqlite"

WORLDCUP_CSV: Path = PROCESSED_DIR / "worldcup_matches.csv"
LEAGUE_CSV: Path = PROCESSED_DIR / "league_matches.csv"
ALL_MATCHES_CSV: Path = PROCESSED_DIR / "all_matches.csv"
COVERAGE_REPORT_MD: Path = PROCESSED_DIR / "data_coverage_report.md"
WORLDCUP_SUMMARY_JSON: Path = PROCESSED_DIR / "_fetch_worldcup_summary.json"
LEAGUE_SUMMARY_JSON: Path = PROCESSED_DIR / "_fetch_league_summary.json"

# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------
WORLDCUP_MASTER_URL = os.environ.get(
    "OPENFOOTBALL_MASTER_URL",
    "https://raw.githubusercontent.com/openfootball/worldcup.json/master/worldcup.json",
)
# Per-year fallback URL pattern (used when a year is not in the master JSON).
WORLDCUP_PER_YEAR_URL_TEMPLATE = os.environ.get(
    "OPENFOOTBALL_PER_YEAR_URL_TEMPLATE",
    "https://raw.githubusercontent.com/openfootball/worldcup.json/master/{year}/{year}-matches.json",
)

FOOTBALL_DATA_BASE_URL = os.environ.get(
    "FOOTBALL_DATA_BASE_URL", "https://www.football-data.co.uk"
)
# Older seasons live under mmz4281/<YYZZ>/<league>.csv
# Current season often lives at the root as <league>.csv
FOOTBALL_DATA_HISTORICAL_URL = (
    "{base}/mmz4281/{yyzz}/{league}.csv"
)
FOOTBALL_DATA_CURRENT_URL = "{base}/{league}.csv"

# ---------------------------------------------------------------------------
# HTTP behaviour
# ---------------------------------------------------------------------------
USER_AGENT = os.environ.get(
    "USER_AGENT", "FootballQuantAI/0.1 (research; non-commercial)"
)
REQUEST_TIMEOUT_SEC = int(os.environ.get("REQUEST_TIMEOUT_SEC", "30"))
RETRY_MAX = int(os.environ.get("RETRY_MAX", "3"))
RETRY_BACKOFF_SEC = float(os.environ.get("RETRY_BACKOFF_SEC", "2"))

# ---------------------------------------------------------------------------
# League / season configuration
# ---------------------------------------------------------------------------
LEAGUES = [
    {"code": "E0",  "competition": "Premier League", "country": "England"},
    {"code": "SP1", "competition": "La Liga",       "country": "Spain"},
    {"code": "I1",  "competition": "Serie A",        "country": "Italy"},
    {"code": "D1",  "competition": "Bundesliga",     "country": "Germany"},
    {"code": "F1",  "competition": "Ligue 1",        "country": "France"},
]
LEAGUE_CODES: list[str] = [lg["code"] for lg in LEAGUES]

# football-data.co.uk earliest coverage varies; 1993 is a safe starting point.
LEAGUE_SEASON_START_YEAR = int(os.environ.get("LEAGUE_SEASON_START_YEAR", "1993"))


def current_season_pair() -> str:
    """Return the two-digit YYZZ for the season containing today.

    Football seasons span two calendar years; we treat Aug -> Jun as one
    season. From July onwards the new season has already begun.
    """
    today = datetime.utcnow()
    year = today.year
    month = today.month
    if month >= 7:
        start = year
    else:
        start = year - 1
    return f"{str(start)[-2:]}{str(start + 1)[-2:]}"


def league_season_pairs() -> list[tuple[str, str]]:
    """Return a list of (yyzz, human_label) for every league season to probe.

    Example: [("9293", "1992-1993"), ("9394", "1993-1994"), ...]
    """
    pairs: list[tuple[str, str]] = []
    end_year = int(current_season_pair()[:2]) + 2000
    for start in range(LEAGUE_SEASON_START_YEAR, end_year + 1):
        yyzz = f"{str(start)[-2:]}{str(start + 1)[-2:]}"
        human = f"{start}-{start + 1}"
        pairs.append((yyzz, human))
    return pairs


# ---------------------------------------------------------------------------
# World Cup year range
# ---------------------------------------------------------------------------
WORLDCUP_YEARS: list[int] = [
    1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974,
    1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014,
    2018, 2022, 2026,
]

# ---------------------------------------------------------------------------
# Odds column priority chain (football-data.co.uk)
# We try Bet365 first, then other books, then the bookmaker-average column.
# ---------------------------------------------------------------------------
ODDS_COLUMNS = {
    "home":  ["B365H", "BWH", "PSH", "WHH", "AvgH"],
    "draw":  ["B365D", "BWD", "PSD", "WHD", "AvgD"],
    "away":  ["B365A", "BWA", "PSA", "WHA", "AvgA"],
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()


# ---------------------------------------------------------------------------
# soccerdata 扩展源（Phase 4）
# ---------------------------------------------------------------------------
# soccerdata 的联赛 ID 格式与本项目 LEAGUES 不一致，用本表转写。
SOCCERDATA_LEAGUES: list[dict] = [
    {"code": "E0",  "competition": "Premier League",  "country": "England",
     "soccerdata_id": "ENG-Premier League"},
    {"code": "SP1", "competition": "La Liga",        "country": "Spain",
     "soccerdata_id": "ESP-La Liga"},
    {"code": "I1",  "competition": "Serie A",        "country": "Italy",
     "soccerdata_id": "ITA-Serie A"},
    {"code": "D1",  "competition": "Bundesliga",     "country": "Germany",
     "soccerdata_id": "GER-Bundesliga"},
    {"code": "F1",  "competition": "Ligue 1",        "country": "France",
     "soccerdata_id": "FRA-Ligue 1"},
]

# soccerdata season 字符串：欧洲跨年用 "2023-2024"
SOCCERDATA_SEASONS: list[str] = [
    "2017-2018", "2018-2019", "2019-2020",
    "2020-2021", "2021-2022", "2022-2023", "2023-2024",
    "2024-2025", "2025-2026",
]

# 缓存目录：默认放项目 data/raw/soccerdata_cache/，可用环境变量覆盖到 SSD/大盘。
# 注意：保持 Path 类型，soccerdata 1.9+ 内部直接 .mkdir()，传字符串会报
# 'str' object has no attribute 'mkdir'。
SOCCERDATA_CACHE_DIR: Path = Path(
    os.environ.get(
        "SOCCERDATA_CACHE_DIR",
        str(PROJECT_ROOT / "data" / "raw" / "soccerdata_cache"),
    )
)

# 扩展数据产出的中间 CSV（暂不直接并入 all_matches；为下一阶段 xG/伤停融合留口）
EXTENDED_MATCHES_CSV: Path = PROCESSED_DIR / "extended_matches.csv"   # FBref schedule (无 xG)
EXTENDED_XG_CSV: Path      = PROCESSED_DIR / "extended_xg.csv"        # Understat xG
EXTENDED_INJURIES_CSV: Path = PROCESSED_DIR / "extended_injuries.csv" # 伤停
EXTENDED_ELO_CSV: Path     = PROCESSED_DIR / "extended_elo.csv"       # 球队 ELO

# 抓取开关：
#   FBref:  schedule(无 xG), 依赖 seleniumbase 绕风控 — 需要本地 Chrome 才能跑
#           默认关闭(在 Windows 服务器/CI 环境下 seleniumbase 装/启动困难)。
#   Understat: 公开 xG 数据, 无风控无外部依赖, 默认开
#   ClubElo: 球队 ELO, 瞬时完成, 默认开
#   Transfermarkt: 伤停, 依赖 Selenium, 默认关
SOCCERDATA_ENABLE_FBREF: bool = os.environ.get("SOCCERDATA_ENABLE_FBREF", "0") == "1"
SOCCERDATA_ENABLE_UNDERSTAT: bool = os.environ.get("SOCCERDATA_ENABLE_UNDERSTAT", "1") == "1"
SOCCERDATA_ENABLE_CLUBELO: bool = os.environ.get("SOCCERDATA_ENABLE_CLUBELO", "1") == "1"
SOCCERDATA_ENABLE_TRANSFERMARKT: bool = os.environ.get("SOCCERDATA_ENABLE_TRANSFERMARKT", "0") == "1"

# ---------------------------------------------------------------------------
# ClubElo 代理：api.clubelo.com 在国内被 DNS 污染（解析到 198.18.0.x 黑洞），
# 走 requests 默认会超时。允许从 .env 指定一个本地代理。
# 留空 = 走 requests 默认（会读系统 HTTP_PROXY/HTTPS_PROXY）。
# ---------------------------------------------------------------------------
CLUBELO_HTTP_PROXY: str = os.environ.get("CLUBELO_HTTP_PROXY", "").strip()
CLUBELO_HTTPS_PROXY: str = os.environ.get("CLUBELO_HTTPS_PROXY", "").strip()
