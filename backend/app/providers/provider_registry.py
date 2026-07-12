"""Provider registry (Phase 7).

Central place to look up providers. We instantiate each provider
once at import time. Providers that need extra init (e.g. StatsBomb
mode) are configured at construction.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from . import provider_cache
from .api_football_provider import ApiFootballProvider
from .base_provider import (
    BaseFootballProvider,
    PAID_PROVIDERS,
    PROVIDER_NOT_CONFIGURED,
    ProviderResult,
    paid_providers_enabled,
    daily_call_limit,
)
from .football_data_org_provider import FootballDataOrgProvider
from .manual_csv_provider import ManualCsvProvider
from .oddspapi_provider import OddsPapiProvider
from .sportmonks_provider import SportmonksProvider
from .statsbomb_provider import StatsBombProvider
from .macauslot_provider import MacauSlotProvider
from .the_odds_api_provider import TheOddsApiProvider

log = logging.getLogger(__name__)


_REGISTRY: dict[str, BaseFootballProvider] = {}


def _ensure_initialized() -> None:
    if _REGISTRY:
        return
    _REGISTRY["api_football"] = ApiFootballProvider()
    _REGISTRY["sportmonks"] = SportmonksProvider()
    _REGISTRY["football_data_org"] = FootballDataOrgProvider()
    _REGISTRY["statsbomb"] = StatsBombProvider()
    _REGISTRY["manual_csv"] = ManualCsvProvider()
    _REGISTRY["macauslot"] = MacauSlotProvider()
    _REGISTRY["the_odds_api"] = TheOddsApiProvider()
    _REGISTRY["oddspapi"] = OddsPapiProvider()


def all_providers() -> list[BaseFootballProvider]:
    _ensure_initialized()
    return list(_REGISTRY.values())


def get_provider(name: str) -> Optional[BaseFootballProvider]:
    _ensure_initialized()
    return _REGISTRY.get(name)


def provider_info() -> list[dict[str, Any]]:
    """Return a list of provider info dicts for the API surface."""
    out: list[dict[str, Any]] = []
    for p in all_providers():
        caps = list(getattr(p, "capabilities", ()) or [])
        used_today = provider_cache.daily_call_count(p.provider_name)
        daily_limit = daily_call_limit()
        out.append({
            "provider": p.provider_name,
            "configured": p.is_configured(),
            "enabled": p.is_enabled(),
            "is_paid": getattr(p, "is_paid", False),
            "capabilities": caps,
            "mode": getattr(p, "mode", lambda: "")() if hasattr(p, "mode") and callable(getattr(p, "mode", None)) else "",
            "rate_limit": {
                "daily_limit": daily_limit,
                "used_today": used_today,
            },
            "note": _provider_note(p),
        })
    return out


def _provider_note(p: BaseFootballProvider) -> str:
    if not p.is_configured():
        return "未配置 API Key，请按 README 设置环境变量。"
    if p.is_paid and not paid_providers_enabled():
        return "付费 provider 未启用（ENABLE_PAID_PROVIDERS=false），可调用免费方法时仍可能被限流。"
    return ""


def free_mode_only() -> bool:
    """True if no paid providers are enabled."""
    for p in all_providers():
        if p.is_paid and p.is_enabled():
            return False
    return True


# ---------------------------------------------------------------------------
# Capability dispatcher
# ---------------------------------------------------------------------------
def call_method(
    provider_name: str,
    method: str,
    *args: Any,
    **kwargs: Any,
) -> ProviderResult:
    """Call a provider method by name. Returns a `ProviderResult`."""
    p = get_provider(provider_name)
    if p is None:
        return ProviderResult(
            success=False,
            data=None,
            error="provider_not_found",
            provider=provider_name,
            data_quality="empty",
        )
    if not p.is_configured():
        return ProviderResult(
            success=False,
            data=None,
            error=PROVIDER_NOT_CONFIGURED,
            provider=provider_name,
            data_quality="empty",
        )
    if p.is_paid and not paid_providers_enabled():
        return ProviderResult(
            success=False,
            data=None,
            error="provider_disabled",
            provider=provider_name,
            data_quality="empty",
        )
    fn = getattr(p, method, None)
    if fn is None or not callable(fn):
        return ProviderResult(
            success=False,
            data=None,
            error="method_not_found",
            provider=provider_name,
            data_quality="empty",
        )
    try:
        return fn(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        log.warning("Provider %s.%s raised: %s", provider_name, method, exc)
        return ProviderResult(
            success=False,
            data=None,
            error=str(exc),
            provider=provider_name,
            data_quality="empty",
        )
