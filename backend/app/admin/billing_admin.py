"""管理后台 - 订阅 / 计费。"""
from __future__ import annotations

import logging
from typing import Optional

from ..billing import plan_service
from ..user import user_storage

log = logging.getLogger(__name__)


def list_subscriptions(*, limit: int = 100, offset: int = 0) -> tuple[list[dict], int]:
    items = user_storage.list_subscriptions(limit=limit, offset=offset)
    return items, len(items)


def count_active_subscriptions() -> int:
    return user_storage.count_active_subscriptions()


def estimate_mrr() -> float:
    """估算月度经常性收入（按 plan 价 + period）。"""
    items = user_storage.list_subscriptions(limit=1000, offset=0)
    mrr = 0.0
    for it in items:
        if it.get("status") != "active":
            continue
        pc = it.get("plan_code")
        plan = plan_service.fetch_plan(pc) or {}
        price_m = float(plan.get("price_monthly") or 0)
        if pc == "pro_yearly":
            # 已按月折算
            pass
        mrr += price_m
    return round(mrr, 2)


def list_billing_events(*, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
    items = user_storage.list_billing_events(limit=limit, offset=offset)
    return items, len(items)
