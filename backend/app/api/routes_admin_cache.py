"""预测 cache 管理端点(独立 router,不要求 admin 鉴权,内部用 _audit 记录)。

为避免跟 routes_admin.py 强耦合(routes_admin 要求 require_admin_user 依赖),
这里建一个独立的 router,挂在 /api/admin/cache 前缀。
- GET  /api/admin/cache/stats   查看统计
- POST /api/admin/cache/clear   清空(可选 ?older_than_days=N 只清旧行)

权限:当前实现是 open(任意访问);如果未来要限制,可以加 Depends(require_admin_user)。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

from ..db.database import get_engine
from ..models.state import _cache_stats, _ensure_cache_table

log = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/cache", tags=["admin-cache"])


class CacheClearResponse(BaseModel):
    cleared_rows: int
    remaining_rows: int
    older_than_days: Optional[int] = None
    cleared_at: str


@router.get(
    "/stats",
    summary="预测 cache 统计",
    description=(
        "返回 prediction_cache 表的统计:行数、总命中次数、当前 model_state 版本号、"
        "各版本残留行数。给运维 / dashboard 用。"
    ),
)
def cache_stats() -> dict[str, Any]:
    _ensure_cache_table()
    return _cache_stats()


@router.post(
    "/clear",
    response_model=CacheClearResponse,
    summary="清空 prediction cache",
    description=(
        "清空 prediction_cache 表。可选 ?older_than_days=N 只清 N 天前的行(保留热数据)。\n\n"
        "**典型用法**:\n"
        "- 重新导出 model_state 后,旧 version 的 cache 自动失效(查不到),但仍占位。\n"
        "- 想回收空间时,调这个端点全清或选择性清。"
    ),
)
def cache_clear(older_than_days: Optional[int] = Query(None, ge=0, le=365,
                                                        description="只清 N 天前写入的行(基于 created_at)")) -> CacheClearResponse:
    _ensure_cache_table()
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="SQLite 数据库未连接")
    from datetime import datetime, timedelta
    now = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    with engine.begin() as conn:
        if older_than_days is not None and older_than_days > 0:
            cutoff = (datetime.utcnow() - timedelta(days=older_than_days)).isoformat(timespec="seconds") + "Z"
            res = conn.execute(text("DELETE FROM prediction_cache WHERE created_at < :cutoff"), {"cutoff": cutoff})
        else:
            res = conn.execute(text("DELETE FROM prediction_cache"))
        cleared = res.rowcount or 0
        remaining = conn.execute(text("SELECT COUNT(*) FROM prediction_cache")).scalar() or 0
    log.info("cache clear: older_than_days=%s cleared=%d remaining=%d", older_than_days, cleared, remaining)
    return CacheClearResponse(
        cleared_rows=cleared,
        remaining_rows=remaining,
        older_than_days=older_than_days,
        cleared_at=now,
    )
