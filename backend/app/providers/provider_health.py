"""Provider health probes (Phase 7).

`check_health()` runs each provider's `health_check()` and returns
the standardised result. We do not actually call the network for
non-`is_enabled()` providers — the `BaseFootballProvider.health_check()`
default is a static OK.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from . import provider_cache
from .base_provider import BaseFootballProvider, ProviderResult, daily_call_limit

log = logging.getLogger(__name__)


def check_health(provider: BaseFootballProvider) -> dict[str, Any]:
    """Return a health dict for the given provider."""
    configured = provider.is_configured()
    enabled = provider.is_enabled()
    try:
        result: ProviderResult = provider.health_check()
    except Exception as exc:  # noqa: BLE001
        log.warning("health_check failed for %s: %s", provider.provider_name, exc)
        result = ProviderResult(
            success=False,
            error=str(exc),
            provider=provider.provider_name,
            fetched_at="",
            data_quality="empty",
        )
    used_today = provider_cache.daily_call_count(provider.provider_name)
    hit_rate = provider_cache.cache_hit_rate(provider.provider_name)
    if not configured:
        status = "unconfigured"
    elif not enabled:
        status = "disabled"
    elif not result.success:
        status = "error"
    else:
        status = "ok" if used_today < daily_call_limit() else "rate_limited"
    return {
        "provider": provider.provider_name,
        "configured": configured,
        "enabled": enabled,
        "is_paid": getattr(provider, "is_paid", False),
        "health": status,
        "last_success": (result.meta or {}).get("last_success") or result.fetched_at,
        "last_error": result.error,
        "used_today": used_today,
        "daily_limit": daily_call_limit(),
        "cache_hit_rate": round(hit_rate, 4),
    }


def check_all(providers: list[BaseFootballProvider]) -> list[dict[str, Any]]:
    return [check_health(p) for p in providers]
