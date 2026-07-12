"""Player mapping service (Phase 7).

Same shape as team_mapping_service. For Phase 7 we only persist
mappings; the prediction model does not use player names directly.
"""
from __future__ import annotations

import logging
from typing import Optional

from .team_mapping_service import upsert_mapping as _upsert, get_mapping as _get

log = logging.getLogger(__name__)


def upsert_player_mapping(
    *,
    internal_name: str,
    provider: str,
    provider_player_id: str,
    provider_name: Optional[str] = None,
    confidence: float = 1.0,
    manual_verified: bool = False,
) -> None:
    _upsert(
        entity_type="player",
        internal_name=internal_name,
        provider=provider,
        provider_entity_id=provider_player_id,
        provider_name=provider_name,
        confidence=confidence,
        manual_verified=manual_verified,
    )


def get_player_mapping(internal_name: str, provider: str) -> Optional[str]:
    return _get("player", internal_name, provider)
