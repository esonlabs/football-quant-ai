"""FastAPI 鉴权依赖：get_current_user / require_pro / require_admin。

设计原则：
- 401：未登录或 token 无效
- 403：已登录但角色 / 订阅不足
- 429：使用次数超限（由 usage_guard 处理）

依赖列表：
- get_optional_user：未登录也放行（仅做解析，返回 None）
- get_current_user：未登录 401
- require_user：等同于 get_current_user
- require_pro_user：pro / admin
- require_admin_user：admin only
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status

from . import jwt_service
from ..user import user_storage as _user_storage  # re-export

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 内存中的轻量 UserContext
# ---------------------------------------------------------------------------
@dataclass
class UserContext:
    user_id: str
    email: str
    name: str
    avatar_url: Optional[str]
    role: str           # guest | free | pro | admin
    plan_code: str      # free | pro_monthly | pro_yearly | admin
    status: str         # active | disabled | deleted
    subscription_status: str  # none | trialing | active | past_due | cancelled | expired
    current_period_end: Optional[str]
    needs_disclaimer_ack: bool

    def is_admin(self) -> bool:
        return self.role == "admin"

    def is_pro(self) -> bool:
        return self.role in {"pro", "admin"}

    def is_authenticated(self) -> bool:
        return self.role != "guest" and bool(self.user_id)


# ---------------------------------------------------------------------------
# 提取 token
# ---------------------------------------------------------------------------
def _extract_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip() or None
    # 也允许直接放 token
    return authorization.strip() or None


# ---------------------------------------------------------------------------
# Guest 默认（未登录）
# ---------------------------------------------------------------------------
def _guest_context() -> UserContext:
    return UserContext(
        user_id="",
        email="",
        name="Guest",
        avatar_url=None,
        role="guest",
        plan_code="free",
        status="active",
        subscription_status="none",
        current_period_end=None,
        needs_disclaimer_ack=False,
    )


# ---------------------------------------------------------------------------
# 主要依赖
# ---------------------------------------------------------------------------
async def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> UserContext:
    """解析 JWT，未登录也返回 guest 上下文，不抛错。"""
    token = _extract_token(authorization)
    if not token:
        return _guest_context()
    payload = jwt_service.safe_decode(token)
    if not payload:
        return _guest_context()
    user_id = payload.get("sub")
    if not user_id:
        return _guest_context()
    try:
        row = _user_storage.fetch_user_by_id(user_id)
    except Exception as exc:  # noqa: BLE001
        log.exception("fetch_user_by_id failed: %s", exc)
        return _guest_context()
    if not row or row.get("status") == "deleted":
        return _guest_context()
    if row.get("status") == "disabled":
        # 账号被禁用，视为未登录
        return _guest_context()
    return UserContext(
        user_id=str(row.get("user_id") or user_id),
        email=str(row.get("email") or ""),
        name=str(row.get("name") or ""),
        avatar_url=row.get("avatar_url"),
        role=str(row.get("role") or "free"),
        plan_code=str(row.get("plan_code") or "free"),
        status=str(row.get("status") or "active"),
        subscription_status=str(row.get("subscription_status") or "none"),
        current_period_end=row.get("subscription_current_period_end"),
        needs_disclaimer_ack=bool(row.get("needs_disclaimer_ack", False)),
    )


async def get_current_user(ctx: UserContext = Depends(get_optional_user)) -> UserContext:
    """要求登录。"""
    if not ctx.is_authenticated():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "未登录或登录已过期", "code": "unauthenticated"},
        )
    return ctx


async def require_user(ctx: UserContext = Depends(get_current_user)) -> UserContext:
    return ctx


async def require_pro_user(ctx: UserContext = Depends(get_current_user)) -> UserContext:
    if not ctx.is_pro():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "需要 Pro 订阅", "code": "pro_required"},
        )
    return ctx


async def require_admin_user(ctx: UserContext = Depends(get_current_user)) -> UserContext:
    if not ctx.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "需要管理员权限", "code": "admin_required"},
        )
    return ctx
