"""管理后台 - 用户管理。"""
from __future__ import annotations

import logging
from typing import Optional

from ..user import user_storage

log = logging.getLogger(__name__)


def list_users(
    *,
    role: Optional[str] = None,
    plan_code: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict], int]:
    items = user_storage.list_users(
        role=role, plan_code=plan_code, search=search, limit=limit, offset=offset
    )
    # count = total
    if role or plan_code or search:
        # 简化：直接再次 count 同样过滤；为了简单，调用 fetch 全量后再过滤。
        all_rows = user_storage.list_users(role=role, plan_code=plan_code, search=search, limit=1000, offset=0)
        total = len(all_rows)
    else:
        cnt = user_storage.count_users()
        total = cnt.get("total", len(items))
    return items, total


def get_user(user_id: str) -> Optional[dict]:
    return user_storage.fetch_user_by_id(user_id)


def update_user(user_id: str, *, role: Optional[str] = None, plan_code: Optional[str] = None, status: Optional[str] = None) -> None:
    if role is not None or plan_code is not None or status is not None:
        from ..db.database import get_session_local
        from sqlalchemy import text
        factory = get_session_local()
        if factory is None:
            return
        s = factory()
        try:
            sets = []
            params: dict = {"uid": user_id, "now": user_storage._now()}
            if role is not None:
                sets.append("role = :role")
                params["role"] = role
            if plan_code is not None:
                sets.append("plan_code = :plan_code")
                params["plan_code"] = plan_code
            if status is not None:
                sets.append("status = :status")
                params["status"] = status
            sets.append("updated_at = :now")
            sql = f"UPDATE users SET {', '.join(sets)} WHERE user_id = :uid"
            s.execute(text(sql), params)
            s.commit()
        finally:
            s.close()
