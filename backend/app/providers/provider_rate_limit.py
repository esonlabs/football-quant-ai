"""Provider rate-limit and circuit breaker (Phase 7).

Wraps a provider call so that:
  1. If the daily call budget is exhausted, the call is rejected
     with `RATE_LIMITED` instead of going out to the network.
  2. We always record the call attempt in the cache / accounting
     tables.

We keep this layer extremely thin — the actual cost estimates live
with each concrete provider.
"""
from __future__ import annotations

import logging
from functools import wraps
from typing import Any, Callable

from . import provider_cache
from .base_provider import (
    PROVIDER_DISABLED,
    PROVIDER_NOT_CONFIGURED,
    RATE_LIMITED,
    BaseFootballProvider,
    ProviderResult,
    daily_call_limit,
    hash_request,
    paid_providers_enabled,
)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def is_paid_provider(provider: BaseFootballProvider) -> bool:
    return bool(getattr(provider, "is_paid", False))


def may_call(provider: BaseFootballProvider) -> tuple[bool, str | None]:
    """Decide whether `provider` may make a network call now.

    Returns (True, None) when allowed, (False, error_code) otherwise.
    """
    if not provider.is_configured():
        return False, PROVIDER_NOT_CONFIGURED
    if is_paid_provider(provider) and not paid_providers_enabled():
        return False, PROVIDER_DISABLED
    used = provider_cache.daily_call_count(provider.provider_name)
    limit = daily_call_limit()
    if used >= limit:
        return False, RATE_LIMITED
    return True, None


# ---------------------------------------------------------------------------
# Decorator
# ---------------------------------------------------------------------------
def cached_call(
    *,
    endpoint: str,
    cost_estimate: float = 0.0,
    ttl_seconds: int | None = None,
):
    """Decorator for provider methods that should hit the cache.

    Usage:
        @cached_call(endpoint="fixtures", cost_estimate=0.001)
        def fetch_fixtures(self, competition, season=None, date=None):
            ...
    """

    def decorator(method: Callable[..., ProviderResult]) -> Callable[..., ProviderResult]:
        @wraps(method)
        def wrapper(self: BaseFootballProvider, *args: Any, **kwargs: Any) -> ProviderResult:
            ttl = int(ttl_seconds) if ttl_seconds is not None else 3600
            # Build a cache key from (endpoint, args, kwargs).
            request_payload = {"endpoint": endpoint, "args": list(args), "kwargs": kwargs}
            request_hash = hash_request(request_payload)
            # 1) Cache lookup.
            cached_response = provider_cache.get_cached(
                provider=self.provider_name,
                endpoint=endpoint,
                request_payload=request_payload,
                ttl_seconds=ttl,
            )
            if cached_response is not None:
                provider_cache.record_call(
                    provider=self.provider_name,
                    endpoint=endpoint,
                    request_payload=request_payload,
                    status_code=200,
                    success=True,
                    cached=True,
                    cost_estimate=0.0,
                )
                return ProviderResult(
                    success=True,
                    data=cached_response.get("data"),
                    provider=self.provider_name,
                    fetched_at=cached_response.get("fetched_at") or "",
                    raw_payload_hash=cached_response.get("raw_payload_hash"),
                    data_quality=cached_response.get("data_quality") or "ok",
                    cached=True,
                    cost_estimate=0.0,
                    meta={"from_cache": True},
                )
            # 2) Rate-limit gate.
            ok, reason = may_call(self)
            if not ok:
                provider_cache.record_call(
                    provider=self.provider_name,
                    endpoint=endpoint,
                    request_payload=request_payload,
                    status_code=429,
                    success=False,
                    error_message=reason,
                    cost_estimate=0.0,
                    cached=False,
                )
                return ProviderResult(
                    success=False,
                    data=None,
                    error=reason,
                    provider=self.provider_name,
                    fetched_at="",
                    data_quality="empty",
                )
            # 3) Make the actual call.
            try:
                result = method(self, *args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                log.warning("Provider %s.%s raised: %s", self.provider_name, endpoint, exc)
                provider_cache.record_call(
                    provider=self.provider_name,
                    endpoint=endpoint,
                    request_payload=request_payload,
                    status_code=500,
                    success=False,
                    error_message=str(exc),
                    cost_estimate=0.0,
                    cached=False,
                )
                return ProviderResult(
                    success=False,
                    data=None,
                    error=str(exc),
                    provider=self.provider_name,
                    fetched_at="",
                    data_quality="empty",
                )
            # 4) Persist + record.
            if result.success:
                provider_cache.set_cached(
                    provider=self.provider_name,
                    endpoint=endpoint,
                    request_payload=request_payload,
                    response={
                        "data": result.data,
                        "fetched_at": result.fetched_at,
                        "raw_payload_hash": result.raw_payload_hash,
                        "data_quality": result.data_quality,
                    },
                    raw_payload=result.data,
                    ttl_seconds=ttl,
                )
            provider_cache.record_call(
                provider=self.provider_name,
                endpoint=endpoint,
                request_payload=request_payload,
                status_code=200 if result.success else 502,
                success=result.success,
                error_message=result.error,
                cost_estimate=cost_estimate if result.success else 0.0,
                cached=False,
            )
            return result

        return wrapper

    return decorator
