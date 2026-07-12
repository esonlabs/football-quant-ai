"""Team mapping service (Phase 7).

Maps internal team names to provider-specific team ids. We keep
this lightweight: an in-process dict is loaded from the
`provider_entity_mapping` table on first call.
"""
from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from typing import Any, Optional

from ..core.config import DB_PATH
from . import enrichment_storage

log = logging.getLogger(__name__)


@contextmanager
def _conn():
    if DB_PATH is None or not DB_PATH.exists():
        conn = sqlite3.connect(":memory:")
    else:
        conn = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def ensure_tables() -> None:
    enrichment_storage.ensure_tables()


def upsert_mapping(
    *,
    entity_type: str,
    internal_name: str,
    provider: str,
    provider_entity_id: str,
    provider_name: Optional[str] = None,
    confidence: float = 1.0,
    manual_verified: bool = False,
) -> None:
    from datetime import datetime
    now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO provider_entity_mapping
                (entity_type, internal_name, provider, provider_entity_id, provider_name,
                 confidence, manual_verified, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(entity_type, internal_name, provider, provider_entity_id) DO UPDATE SET
                provider_name = excluded.provider_name,
                confidence = excluded.confidence,
                manual_verified = excluded.manual_verified,
                updated_at = excluded.updated_at
            """,
            (
                entity_type,
                internal_name,
                provider,
                provider_entity_id,
                provider_name,
                float(confidence),
                1 if manual_verified else 0,
                now,
                now,
            ),
        )
        conn.commit()


def get_mapping(entity_type: str, internal_name: str, provider: str) -> Optional[str]:
    with _conn() as conn:
        row = conn.execute(
            """
            SELECT provider_entity_id FROM provider_entity_mapping
             WHERE entity_type = ? AND internal_name = ? AND provider = ?
             ORDER BY confidence DESC, updated_at DESC LIMIT 1
            """,
            (entity_type, internal_name, provider),
        ).fetchone()
        return str(row["provider_entity_id"]) if row else None
