"""Application configuration.

Single source of truth for paths, environment-variable overrides, and
constants used across the FastAPI layer. We deliberately do NOT
re-implement Phase 1's `config.py` (which lives in `backend/scripts/`
and is used by the data fetchers). This module is for the API server.
"""
from __future__ import annotations

import logging
import os
import json
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# __file__ = .../backend/app/core/config.py
# parents[0] = core, parents[1] = app, parents[2] = backend, parents[3] = project_root
BACKEND_DIR: Path = Path(__file__).resolve().parents[2].resolve()
PROJECT_ROOT: Path = BACKEND_DIR.parent
DATA_DIR: Path = PROJECT_ROOT / "data"
PROCESSED_DIR: Path = DATA_DIR / "processed"
DB_PATH: Path = DATA_DIR / "football_quant_ai.sqlite"
ALL_MATCHES_CSV: Path = PROCESSED_DIR / "all_matches.csv"
COVERAGE_REPORT_MD: Path = PROCESSED_DIR / "data_coverage_report.md"


# ---------------------------------------------------------------------------
# API behaviour
# ---------------------------------------------------------------------------
API_TITLE = "Football Quant AI API"
API_DESCRIPTION = (
    "Football Quant AI 第八阶段后端 API。\n\n"
    "本接口在第一至七阶段基础上，新增用户系统、订阅付费、权限控制、"
    "报告导出与管理后台：支持 Google OAuth 登录、Creem 支付、"
    "免费 / Pro / 管理员角色、每日使用次数限制、PDF / Markdown 报告导出。\n\n"
    "**重要声明**：所有回测、预测、赔率、增强数据结果仅为数据分析参考，"
    "不构成投注建议。历史回测与增强数据表现不代表未来比赛一定命中。"
    "系统不会伪造伤停、阵容、xG、实时赔率或支付状态。"
)
API_VERSION = "0.8.0"

def _parse_cors_origins(raw: str | None) -> list[str]:
    """Parse a JSON array or comma-separated CORS origin list."""
    if not raw:
        return ["http://localhost:3000", "http://127.0.0.1:3000"]
    value = raw.strip()
    if value.startswith(("[", "{")):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("CORS_ORIGINS must be JSON or comma-separated origins") from exc
        if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
            raise ValueError("CORS_ORIGINS JSON value must be an array of strings")
        origins = [item.strip() for item in parsed if item.strip()]
    else:
        origins = [item.strip() for item in value.split(",") if item.strip()]
    if not origins:
        raise ValueError("CORS_ORIGINS must contain at least one origin")
    return origins


CORS_ORIGINS: list[str] = _parse_cors_origins(os.environ.get("CORS_ORIGINS"))

# Base URL for auth callbacks (OAuth redirect_uri, email links, etc.).
# Override in production with the public hostname via the API_BASE_URL env var.
API_BASE_URL: str = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")

LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO").upper()


def get_db_path() -> Path:
    """Return the SQLite path if it exists, else the CSV fallback path."""
    return DB_PATH


def get_csv_path() -> Path:
    return ALL_MATCHES_CSV


def configure_logging() -> None:
    """Initialize root logging once."""
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
