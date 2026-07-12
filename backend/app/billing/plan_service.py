"""套餐同步与定义。

启动时调用 `seed_plans` 把 DEFAULT_PLANS 写入 SQLite 的 plans 表。
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from sqlalchemy.engine import Engine

from ..auth.permissions import DEFAULT_PLANS
from ..user import user_storage

log = logging.getLogger(__name__)


def seed_plans(engine: Optional[Engine] = None) -> int:
    """写入默认套餐，返回写入条数。"""
    return user_storage.upsert_plans(DEFAULT_PLANS)


def fetch_plan(plan_code: str) -> Optional[dict]:
    return user_storage.fetch_plan(plan_code)


def list_plans() -> list[dict]:
    return user_storage.list_plans()


# 环境变量中可定制价格（Creem 后台可与之一致）
def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def get_display_price(plan_code: str) -> dict[str, float]:
    """返回展示价格（受 env 覆盖）。"""
    plans = {p["plan_code"]: p for p in DEFAULT_PLANS}
    if plan_code not in plans:
        return {"monthly": 0.0, "yearly": 0.0, "currency": "USD"}
    base = plans[plan_code]
    monthly = _env_float(
        f"BILLING_PRICE_{plan_code.upper()}_MONTHLY", base["price_monthly"]
    )
    yearly = _env_float(
        f"BILLING_PRICE_{plan_code.upper()}_YEARLY", base["price_yearly"]
    )
    return {"monthly": monthly, "yearly": yearly, "currency": "USD"}
