"""管理后台 - 顶层服务。"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..user import user_storage
from . import billing_admin, system_admin, usage_admin

log = logging.getLogger(__name__)


def build_overview() -> dict[str, Any]:
    counts = user_storage.count_users()
    today = usage_admin.usage_today()
    mrr = billing_admin.estimate_mrr()
    active_subs = billing_admin.count_active_subscriptions()
    pcosts = system_admin.provider_costs()
    api_calls_today = sum(c.get("calls_today", 0) for c in pcosts)
    cost_today = round(sum(c.get("estimated_cost_usd", 0) for c in pcosts), 4)
    return {
        "users": {
            "total": counts.get("total", 0),
            "free": counts.get("free", 0),
            "pro": counts.get("pro", 0),
            "admin": counts.get("admin", 0),
        },
        "usage_today": {
            "predictions": int(today.get("prediction") or 0),
            "odds_analyses": int(today.get("odds_analysis") or 0),
            "backtests": int(today.get("backtest") or 0),
            "report_exports": int(today.get("report_export") or 0),
        },
        "billing": {
            "active_subscriptions": active_subs,
            "monthly_recurring_revenue": mrr,
        },
        "providers": {
            "api_calls_today": api_calls_today,
            "estimated_cost_today": cost_today,
        },
        "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
    }
