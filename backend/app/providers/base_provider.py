"""Third-party football data provider abstractions (Phase 7).

All concrete providers must inherit `BaseFootballProvider`. The base
class enforces a uniform result wrapper (`ProviderResult`) and a
graceful-degradation contract: when a capability is not supported, a
provider returns an empty list / `capability_not_supported` instead
of raising.

Important rules followed by all providers:

- API keys are read from environment at construction time, never
  hard-coded.
- If `is_paid` and `ENABLE_PAID_PROVIDERS=false`, every network call
  is short-circuited to return an empty / `disabled` result.
- All network errors are caught and returned as structured
  `ProviderResult(success=False, error=...)`.
- The `capability_not_supported` symbol is returned for methods that
  a particular provider does not implement.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Optional

log = logging.getLogger(__name__)


# Symbol used by providers to signal "this method is not implemented
# for the given provider". Callers should treat it as an empty result.
CAPABILITY_NOT_SUPPORTED = "capability_not_supported"

PROVIDER_NOT_CONFIGURED = "provider_not_configured"
PROVIDER_DISABLED = "provider_disabled"
RATE_LIMITED = "rate_limited"

# Sentinel for "this provider requires a paid subscription". The project
# deliberately ships with no paid providers — every external source must
# be free. Exposed as an empty tuple so provider_registry can import it
# unconditionally without hard-coding provider classes here.
PAID_PROVIDERS: tuple = ()


# ---------------------------------------------------------------------------
# Configuration helpers
# ---------------------------------------------------------------------------
def env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "y", "on")


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def env_str(name: str, default: str = "") -> str:
    return os.environ.get(name, default) or default


def paid_providers_enabled() -> bool:
    """Return True if the global `ENABLE_PAID_PROVIDERS` switch is on."""
    return env_flag("ENABLE_PAID_PROVIDERS", default=False)


def cache_ttl_seconds() -> int:
    return env_int("API_CACHE_TTL_SECONDS", 3600)


def daily_call_limit() -> int:
    return env_int("API_DAILY_CALL_LIMIT", 1000)


def hash_request(payload: Any) -> str:
    """Stable hash for cache keys."""
    try:
        s = json.dumps(payload, sort_keys=True, default=str)
    except TypeError:
        s = repr(payload)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Result wrapper
# ---------------------------------------------------------------------------
@dataclass
class ProviderResult:
    """Uniform wrapper for provider responses.

    Attributes
    ----------
    success : bool
        True if the provider returned data without error.
    data : Any
        Payload. By convention: list[dict] for collection endpoints,
        dict for single-resource endpoints, None if the method is not
        supported.
    error : Optional[str]
        Error string when `success` is False; one of:
        `capability_not_supported`, `provider_not_configured`,
        `provider_disabled`, `rate_limited`, or a free-form error.
    provider : str
        Provider name (e.g. "api_football").
    fetched_at : str
        UTC ISO timestamp of when the result was produced.
    raw_payload_hash : Optional[str]
        Hash of the underlying payload, for cache lookups.
    data_quality : str
        "ok" / "partial" / "stale" / "empty" — never "ok" with empty
        data; we set "empty" instead.
    cached : bool
        True if served from cache, False if freshly fetched.
    cost_estimate : float
        Rough USD cost estimate for this call (always 0.0 for
        free providers).
    meta : dict
        Free-form extra context (e.g. response headers, status code).
    """
    success: bool
    data: Any = None
    error: Optional[str] = None
    provider: str = ""
    fetched_at: str = ""
    raw_payload_hash: Optional[str] = None
    data_quality: str = "ok"
    cached: bool = False
    cost_estimate: float = 0.0
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "provider": self.provider,
            "fetched_at": self.fetched_at,
            "raw_payload_hash": self.raw_payload_hash,
            "data_quality": self.data_quality,
            "cached": self.cached,
            "cost_estimate": self.cost_estimate,
            "meta": self.meta,
        }


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------
class BaseFootballProvider:
    """Abstract base for all third-party providers.

    Subclasses must:
      * set `provider_name` and `is_paid`
      * set `capabilities` (list of method names they implement)
      * override the methods they support; unsupported ones should
        call `_not_supported()`.
    """

    provider_name: str = ""
    is_paid: bool = False
    capabilities: tuple[str, ...] = ()

    def __init__(self) -> None:
        self._checked_at: float = time.time()

    # ----- meta helpers -----
    def is_configured(self) -> bool:
        """True if this provider has enough config to make a real call.

        Default implementation returns False. Subclasses that have a
        real API key override this.
        """
        return False

    def is_enabled(self) -> bool:
        """True if the global switch allows this provider to run."""
        if not self.is_configured():
            return False
        if self.is_paid and not paid_providers_enabled():
            return False
        return True

    # ----- capability gates -----
    def _not_supported(self) -> ProviderResult:
        return ProviderResult(
            success=False,
            data=None,
            error=CAPABILITY_NOT_SUPPORTED,
            provider=self.provider_name,
            fetched_at=self._now(),
            data_quality="empty",
        )

    def _not_configured(self) -> ProviderResult:
        return ProviderResult(
            success=False,
            data=None,
            error=PROVIDER_NOT_CONFIGURED,
            provider=self.provider_name,
            fetched_at=self._now(),
            data_quality="empty",
        )

    def _disabled(self) -> ProviderResult:
        return ProviderResult(
            success=False,
            data=None,
            error=PROVIDER_DISABLED,
            provider=self.provider_name,
            fetched_at=self._now(),
            data_quality="empty",
        )

    def _now(self) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # ----- endpoints -----
    def health_check(self) -> ProviderResult:
        """Light liveness probe. Default: a static 'ok' marker."""
        return ProviderResult(
            success=True,
            data={"status": "ok", "configured": self.is_configured()},
            provider=self.provider_name,
            fetched_at=self._now(),
            data_quality="ok",
        )

    def get_fixtures(
        self,
        competition: str,
        season: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_match_detail(self, provider_match_id: str) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_injuries(
        self,
        competition: str,
        season: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_lineups(self, provider_match_id: str) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_odds(
        self,
        provider_match_id: Optional[str] = None,
        competition: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_xg(self, provider_match_id: str) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_team_stats(self, team: str, competition: str, season: str) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def get_player_stats(
        self,
        player_id: Optional[str] = None,
        team: Optional[str] = None,
    ) -> ProviderResult:
        if not self.is_enabled():
            return self._not_enabled_result()
        return self._not_supported()

    def _not_enabled_result(self) -> ProviderResult:
        if not self.is_configured():
            return self._not_configured()
        return self._disabled()
