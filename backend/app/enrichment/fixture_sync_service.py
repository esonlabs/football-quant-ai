"""Fixture sync service (Phase 7).

Glue between providers and the SQLite enrichment tables. Iterates
the configured provider list and upserts results.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..providers import provider_registry
from . import enrichment_storage

log = logging.getLogger(__name__)


def sync_fixtures(
    *,
    provider: str,
    competition: str,
    season: Optional[str] = None,
    date: Optional[str] = None,
) -> dict[str, Any]:
    """Run `provider.get_fixtures(...)` and persist the result."""
    p = provider_registry.get_provider(provider)
    if p is None:
        return {"synced": 0, "failed": ["provider_not_found"], "note": f"未知 provider: {provider}"}
    result = p.get_fixtures(competition=competition, season=season, date=date)
    if not result.success or not isinstance(result.data, list):
        return {
            "synced": 0,
            "failed": [result.error or "no_data"],
            "note": result.error or "provider returned no data",
        }
    rows = [r for r in result.data if isinstance(r, dict)]
    n = enrichment_storage.upsert_fixtures(rows)
    return {
        "synced": n,
        "failed": [],
        "note": f"已同步 {n} 条 fixtures。cached={result.cached}",
    }
