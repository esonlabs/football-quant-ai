"""权限 / 角色 / 套餐工具。"""
from __future__ import annotations

import logging
import os
from typing import Optional

log = logging.getLogger(__name__)

ROLE_GUEST = "guest"
ROLE_FREE = "free"
ROLE_PRO = "pro"
ROLE_ADMIN = "admin"

PLAN_FREE = "free"
PLAN_PRO_MONTHLY = "pro_monthly"
PLAN_PRO_YEARLY = "pro_yearly"
PLAN_ADMIN = "admin"


def _env_int(name: str, default: int) -> int:
    try:
        v = int(os.environ.get(name, default))
        return max(0, v)
    except (TypeError, ValueError):
        return default


# 每日使用次数限制
FREE_DAILY_PREDICTION_LIMIT: int = _env_int("FREE_DAILY_PREDICTION_LIMIT", 5)
FREE_DAILY_ODDS_ANALYSIS_LIMIT: int = _env_int("FREE_DAILY_ODDS_ANALYSIS_LIMIT", 3)
FREE_DAILY_BACKTEST_LIMIT: int = _env_int("FREE_DAILY_BACKTEST_LIMIT", 0)

PRO_DAILY_PREDICTION_LIMIT: int = _env_int("PRO_DAILY_PREDICTION_LIMIT", 100)
PRO_DAILY_ODDS_ANALYSIS_LIMIT: int = _env_int("PRO_DAILY_ODDS_ANALYSIS_LIMIT", 50)
PRO_DAILY_BACKTEST_LIMIT: int = _env_int("PRO_DAILY_BACKTEST_LIMIT", 10)


# 套餐默认定义（用于 plan_service 读取并写入 plans 表）
DEFAULT_PLANS: list[dict] = [
    {
        "plan_code": PLAN_FREE,
        "plan_name": "Free",
        "price_monthly": 0,
        "price_yearly": 0,
        "currency": "USD",
        "daily_prediction_limit": FREE_DAILY_PREDICTION_LIMIT,
        "daily_odds_analysis_limit": FREE_DAILY_ODDS_ANALYSIS_LIMIT,
        "daily_backtest_limit": FREE_DAILY_BACKTEST_LIMIT,
        "can_export_pdf": False,
        "can_access_value_analysis": True,
        "can_access_backtest": False,
        "can_access_enrichment": "partial",
        "can_access_admin": False,
    },
    {
        "plan_code": PLAN_PRO_MONTHLY,
        "plan_name": "Pro Monthly",
        "price_monthly": 19,
        "price_yearly": 19 * 12,
        "currency": "USD",
        "daily_prediction_limit": PRO_DAILY_PREDICTION_LIMIT,
        "daily_odds_analysis_limit": PRO_DAILY_ODDS_ANALYSIS_LIMIT,
        "daily_backtest_limit": PRO_DAILY_BACKTEST_LIMIT,
        "can_export_pdf": True,
        "can_access_value_analysis": True,
        "can_access_backtest": True,
        "can_access_enrichment": True,
        "can_access_admin": False,
    },
    {
        "plan_code": PLAN_PRO_YEARLY,
        "plan_name": "Pro Yearly",
        "price_monthly": 149 / 12,  # 用于展示每月折算价
        "price_yearly": 149,
        "currency": "USD",
        "daily_prediction_limit": PRO_DAILY_PREDICTION_LIMIT,
        "daily_odds_analysis_limit": PRO_DAILY_ODDS_ANALYSIS_LIMIT,
        "daily_backtest_limit": PRO_DAILY_BACKTEST_LIMIT,
        "can_export_pdf": True,
        "can_access_value_analysis": True,
        "can_access_backtest": True,
        "can_access_enrichment": True,
        "can_access_admin": False,
    },
    {
        "plan_code": PLAN_ADMIN,
        "plan_name": "Admin",
        "price_monthly": 0,
        "price_yearly": 0,
        "currency": "USD",
        "daily_prediction_limit": 0,  # 0 在 usage_guard 中视为"无限制"
        "daily_odds_analysis_limit": 0,
        "daily_backtest_limit": 0,
        "can_export_pdf": True,
        "can_access_value_analysis": True,
        "can_access_backtest": True,
        "can_access_enrichment": True,
        "can_access_admin": True,
    },
]


def is_pro_role(role: str) -> bool:
    return role in {ROLE_PRO, ROLE_ADMIN}


def is_admin_role(role: str) -> bool:
    return role == ROLE_ADMIN


def can_export_pdf(plan_code: str) -> bool:
    return plan_code in {PLAN_PRO_MONTHLY, PLAN_PRO_YEARLY, PLAN_ADMIN}


def can_access_backtest(plan_code: str) -> bool:
    return plan_code in {PLAN_PRO_MONTHLY, PLAN_PRO_YEARLY, PLAN_ADMIN}
