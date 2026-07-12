"""Provider cache backed by SQLite (Phase 7).

Schema is created lazily on first call. We use a single table
`provider_cache` keyed by (provider, endpoint, request_hash). Each
row stores:
  * the response JSON
  * a hash of the underlying raw payload
  * expires_at (UTC ISO)
  * created_at

Design:
  * Reads are O(1) on (provider, endpoint, request_hash) → cached or
    miss.
  * If a row is expired we treat it as a miss but keep the row
    (TTL-based GC runs separately).
  * `record_call()` writes a row in `provider_api_calls` for cost /
    rate-limit accounting; it is the *only* required write to keep
    the system in a consistent state.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------
_DDL = [
    """
    CREATE TABLE IF NOT EXISTS provider_cache (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        request_hash TEXT NOT NULL,
        response_json TEXT,
        raw_payload_hash TEXT,
        expires_at TEXT,
        created_at TEXT,
        UNIQUE(provider, endpoint, request_hash)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS provider_api_calls (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        provider TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        request_hash TEXT,
        status_code INTEGER,
        success INTEGER DEFAULT 0,
        error_message TEXT,
        cost_estimate REAL DEFAULT 0,
        cached INTEGER DEFAULT 0,
        created_at TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_provider_api_calls_p ON provider_api_calls(provider, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_provider_cache_lookup ON provider_cache(provider, endpoint, request_hash)",
]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _hash(payload: Any) -> str:
    try:
        s = json.dumps(payload, sort_keys=True, default=str)
    except TypeError:
        s = repr(payload)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------
def get_db_path() -> Path:
    """Return the project SQLite path. Re-uses the main football DB."""
    from ..core.config import DB_PATH
    return DB_PATH


@contextmanager
def _conn() -> Iterator[sqlite3.Connection]:
    path = get_db_path()
    if not path.exists():
        # If the DB doesn't exist, fall back to an in-memory database.
        # This is rare in production but keeps the cache module importable
        # in tests / dry runs.
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
        return
    conn = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            for ddl in _DDL:
                conn.execute(ddl)
        yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def ensure_tables() -> None:
    with _conn() as conn:
        pass  # DDL ran in __enter__


def get_cached(
    *,
    provider: str,
    endpoint: str,
    request_payload: Any,
    ttl_seconds: int,
) -> Optional[dict[str, Any]]:
    """Return the cached response for the given (provider, endpoint, payload)
    if it exists and is not expired, else None.

    The cached entry is the dict previously written by `set_cached` or
    the original provider response (we store the parsed JSON, not the
    raw bytes)."""
    request_hash = _hash(request_payload)
    with _conn() as conn:
        row = conn.execute(
            """
            SELECT response_json, expires_at
              FROM provider_cache
             WHERE provider = ? AND endpoint = ? AND request_hash = ?
            """,
            (provider, endpoint, request_hash),
        ).fetchone()
        if not row:
            return None
        try:
            expires_at = row["expires_at"]
            if expires_at and expires_at < _now():
                return None
            return json.loads(row["response_json"] or "{}")
        except (json.JSONDecodeError, KeyError, TypeError):
            return None


def set_cached(
    *,
    provider: str,
    endpoint: str,
    request_payload: Any,
    response: Any,
    raw_payload: Any = None,
    ttl_seconds: int = 3600,
) -> None:
    """Persist the response under (provider, endpoint, request_hash)."""
    request_hash = _hash(request_payload)
    raw_hash = _hash(raw_payload if raw_payload is not None else response)
    try:
        response_json = json.dumps(response, ensure_ascii=False, default=str)
    except TypeError:
        response_json = json.dumps(str(response), ensure_ascii=False)
    now = time.time()
    expires_at = time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + max(1, int(ttl_seconds))),
    )
    created_at = _now()
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO provider_cache
                (provider, endpoint, request_hash, response_json, raw_payload_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider, endpoint, request_hash) DO UPDATE SET
                response_json = excluded.response_json,
                raw_payload_hash = excluded.raw_payload_hash,
                expires_at = excluded.expires_at,
                created_at = excluded.created_at
            """,
            (provider, endpoint, request_hash, response_json, raw_hash, expires_at, created_at),
        )


def record_call(
    *,
    provider: str,
    endpoint: str,
    request_payload: Any,
    status_code: int,
    success: bool,
    error_message: Optional[str] = None,
    cost_estimate: float = 0.0,
    cached: bool = False,
) -> None:
    """Append a call record to `provider_api_calls`."""
    request_hash = _hash(request_payload)
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO provider_api_calls
                (provider, endpoint, request_hash, status_code, success, error_message, cost_estimate, cached, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                provider,
                endpoint,
                request_hash,
                int(status_code) if status_code is not None else None,
                1 if success else 0,
                error_message,
                float(cost_estimate or 0.0),
                1 if cached else 0,
                _now(),
            ),
        )


def daily_call_count(provider: str, *, day_utc: Optional[str] = None) -> int:
    """Return how many non-cached calls were made today (UTC) for `provider`."""
    if day_utc is None:
        day_utc = time.strftime("%Y-%m-%d", time.gmtime())
    with _conn() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS n FROM provider_api_calls
             WHERE provider = ?
               AND substr(created_at, 1, 10) = ?
               AND cached = 0
            """,
            (provider, day_utc),
        ).fetchone()
        return int(row["n"] or 0) if row else 0


def cache_hit_rate(provider: str) -> float:
    """Return cache hit-rate in [0, 1] for the given provider."""
    with _conn() as conn:
        row = conn.execute(
            """
            SELECT
                SUM(CASE WHEN cached = 1 THEN 1 ELSE 0 END) AS hits,
                COUNT(*) AS total
              FROM provider_api_calls
             WHERE provider = ?
            """,
            (provider,),
        ).fetchone()
        if not row or not row["total"]:
            return 0.0
        return float(row["hits"] or 0) / float(row["total"])


def gc_expired() -> int:
    """Delete expired cache rows. Returns the number removed."""
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM provider_cache WHERE expires_at IS NOT NULL AND expires_at < ?",
            (_now(),),
        )
        return int(cur.rowcount or 0)
