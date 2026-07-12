"""认证服务：用户登录 / 写入用户表 / 创建订阅。"""
from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime
from typing import Any, Optional

from ..user import user_storage
from . import google_oauth, jwt_service
from .permissions import PLAN_FREE, ROLE_FREE

log = logging.getLogger(__name__)


def _new_user_id() -> str:
    return f"usr_{secrets.token_hex(8)}"


def _new_history_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


# ---------------------------------------------------------------------------
# Google OAuth
# ---------------------------------------------------------------------------
async def login_or_register_with_google(code: str, state: Optional[str] = None) -> dict[str, Any]:
    """用 Google 授权码登录或注册。返回 token + user。"""
    if not google_oauth.is_configured():
        raise RuntimeError("Google OAuth 未配置")
    if not google_oauth.validate_state(state):
        raise RuntimeError("Google OAuth state 无效或已过期")
    token_resp = await google_oauth.exchange_code(code)
    access_token = token_resp.get("access_token")
    if not access_token:
        raise RuntimeError("Google 返回的 access_token 为空")
    info = await google_oauth.fetch_userinfo(access_token)
    email = str(info.get("email") or "").strip().lower()
    google_id = str(info.get("id") or info.get("sub") or "").strip()
    if not email or not google_id:
        raise RuntimeError("Google userinfo 缺少 email/id")
    name = str(info.get("name") or email.split("@")[0])
    avatar = info.get("picture")
    return _upsert_google_user(
        email=email,
        name=name,
        avatar_url=avatar,
        google_id=google_id,
        access_token=access_token,
        refresh_token=token_resp.get("refresh_token"),
        expires_in=token_resp.get("expires_in"),
    )


def _upsert_google_user(
    *,
    email: str,
    name: str,
    avatar_url: Optional[str],
    google_id: str,
    access_token: str,
    refresh_token: Optional[str] = None,
    expires_in: Optional[int] = None,
) -> dict[str, Any]:
    """查找或创建用户，更新 last_login_at。"""
    user = user_storage.fetch_user_by_email(email)
    if user is None:
        user_id = _new_user_id()
        user_storage.create_user(
            user_id=user_id,
            email=email,
            name=name,
            avatar_url=avatar_url,
            role=ROLE_FREE,
            plan_code=PLAN_FREE,
        )
        user = user_storage.fetch_user_by_id(user_id) or {}
    else:
        user_storage.update_user_profile(
            user_id=user.get("user_id"),
            name=name,
            avatar_url=avatar_url,
        )

    user_storage.upsert_auth_account(
        user_id=user.get("user_id"),
        provider="google",
        provider_account_id=google_id,
        email=email,
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )
    user_storage.touch_last_login(user.get("user_id"))

    role = user.get("role") or ROLE_FREE
    plan_code = user.get("plan_code") or PLAN_FREE
    token = jwt_service.create_access_token(
        user_id=user.get("user_id"),
        role=role,
        plan_code=plan_code,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user.get("user_id"),
            "email": user.get("email") or email,
            "name": user.get("name") or name,
            "avatar_url": user.get("avatar_url") or avatar_url,
            "role": role,
            "plan_code": plan_code,
        },
    }


# ---------------------------------------------------------------------------
# 免责声明
# ---------------------------------------------------------------------------
def record_disclaimer_ack(
    *,
    user_id: str,
    version: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    """记录用户对某版本免责的确认。"""
    user_storage.upsert_disclaimer_ack(
        user_id=user_id,
        version=version,
        ip_address=ip_address,
        user_agent=user_agent,
    )


def get_disclaimer_status(user_id: str, current_version: str) -> dict[str, Any]:
    """返回用户是否已确认当前版本。"""
    ack = user_storage.fetch_disclaimer_ack(user_id, current_version)
    return {
        "requires_ack": ack is None,
        "current_version": current_version,
        "acknowledged_version": ack.get("disclaimer_version") if ack else None,
        "acknowledged_at": ack.get("acknowledged_at") if ack else None,
    }
