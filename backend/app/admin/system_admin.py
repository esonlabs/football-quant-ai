"""管理后台 - Provider / 系统健康。"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..auth import google_oauth
from ..billing import creem_client
from ..providers import provider_registry

log = logging.getLogger(__name__)


def provider_costs() -> list[dict[str, Any]]:
    """汇总 Provider 健康 + 估算成本。

    成本估算（极简）：
    - is_paid=True 的 provider，假设 $0.01/次（仅展示用，不是真实账单）
    - 实际账单请以 Creem / API-Football 后台为准
    """
    out: list[dict[str, Any]] = []
    for p in provider_registry.all_providers():
        try:
            info = p.health()
        except Exception as exc:  # noqa: BLE001
            info = {"configured": False, "enabled": False, "last_error": str(exc)}
        try:
            stats = p.usage_stats() if hasattr(p, "usage_stats") else {}
        except Exception:  # noqa: BLE001
            stats = {}
        is_paid = bool(getattr(p, "is_paid", False))
        used = int(stats.get("used_today") or 0)
        cost = round(used * 0.01, 4) if is_paid else 0.0
        out.append(
            {
                "provider": getattr(p, "provider_id", getattr(p, "name", "unknown")),
                "calls_today": used,
                "daily_limit": int(stats.get("daily_limit") or 0),
                "estimated_cost_usd": cost,
                "enabled": bool(info.get("enabled")),
                "is_paid": is_paid,
                "cache_hit_rate": float(stats.get("cache_hit_rate") or 0),
                "note": info.get("last_error") or "",
            }
        )
    return out


def system_health() -> dict[str, Any]:
    from ..db.database import get_engine
    engine = get_engine()
    db_ok = bool(engine is not None)
    plans = []
    try:
        from ..billing.plan_service import list_plans
        plans = list_plans()
    except Exception:  # noqa: BLE001
        plans = []
    providers_cfg = []
    for p in provider_registry.all_providers():
        try:
            if p.is_configured():
                providers_cfg.append(getattr(p, "provider_id", "unknown"))
        except Exception:  # noqa: BLE001
            pass
    return {
        "database_connected": db_ok,
        "plan_seed_present": len(plans) > 0,
        "providers_configured": providers_cfg,
        "google_oauth_configured": google_oauth.is_configured(),
        "creem_configured": creem_client.is_configured(),
        "resend_configured": bool(__import__("os").environ.get("RESEND_API_KEY")),
        "version": "0.8.0",
        "note": "管理后台只用于内部运营，不暴露给普通用户。",
    }
