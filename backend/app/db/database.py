"""Database engine + session factory.

We use SQLAlchemy 2.x (already required by Phase 1). The connection is
read-only by default: we never write to the database from the API
server. The session lifecycle is managed per-request by FastAPI's
dependency injection.
"""
from __future__ import annotations

import logging
import sqlite3
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..core.config import DB_PATH, get_db_path

log = logging.getLogger(__name__)

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    # This listener is registered on SQLAlchemy's base Engine class, so it is
    # also invoked for PostgreSQL/MySQL engines. SQLite PRAGMAs must never be
    # sent to those connections.
    if not isinstance(dbapi_connection, sqlite3.Connection):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


def _build_url(path) -> str:
    """Build a SQLAlchemy URL for SQLite. Use 3 slashes for a relative path."""
    return f"sqlite:///{path}"


def get_engine() -> Engine:
    """Lazily build the SQLAlchemy engine. Returns None when the DB file
    is missing — callers should treat that as 'no data available'.
    """
    global _engine
    if _engine is not None:
        return _engine
    if not get_db_path().exists():
        log.warning("SQLite not found at %s; engine will be None", get_db_path())
        return None  # type: ignore[return-value]
    # check_same_thread=False is required for SQLite + multi-threaded FastAPI.
    _engine = create_engine(
        _build_url(DB_PATH),
        connect_args={"check_same_thread": False},
        future=True,
    )
    log.info("SQLAlchemy engine ready: %s", DB_PATH)
    return _engine


def get_session_local() -> Optional[sessionmaker]:
    global _SessionLocal
    if _SessionLocal is not None:
        return _SessionLocal
    engine = get_engine()
    if engine is None:
        return None
    _SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return _SessionLocal


def get_db() -> Generator[Optional[Session], None, None]:
    """FastAPI dependency: yield a SQLAlchemy session, then close it."""
    factory = get_session_local()
    if factory is None:
        yield None
        return
    db = factory()
    try:
        yield db
    finally:
        db.close()
