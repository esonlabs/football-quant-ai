"""Health check endpoint."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core.config import API_TITLE
from ..db.database import get_db

log = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", summary="健康检查")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return basic service status and DB connectivity flag."""
    db_ok = False
    if db is not None:
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        except Exception as exc:  # noqa: BLE001
            log.warning("Database health check failed: %s", exc)
    payload: dict[str, Any] = {
        "status": "ok" if db_ok else "degraded",
        "service": API_TITLE,
        "database_connected": db_ok,
    }
    if not db_ok:
        payload["warning"] = (
            "数据库不可用。SQLite 用户请先运行 "
            "python backend/scripts/run_all_pipeline.py 生成数据库。"
        )
    return payload
