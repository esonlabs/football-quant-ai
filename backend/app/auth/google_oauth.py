"""Google OAuth 登录。

流程：
1. `/api/auth/google/login` 生成 state + 登录 URL 返回前端
2. 用户授权后 Google 跳到 `GOOGLE_REDIRECT_URI` 并附带 `code`
3. 后端用 `code` 换 `access_token`，再拉 `/oauth2/v2/userinfo`
4. 在 `users` + `auth_accounts` 中查找 / 创建用户
5. 签发内部 JWT 返回给前端

未配置 Google OAuth（缺 client id / secret）时返回
`auth_not_configured`，前端按钮显示"暂未配置登录"。
"""
from __future__ import annotations

import json
import base64
import hashlib
import hmac
import logging
import os
import secrets
import time
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

# 需要从 userinfo 拿到的字段
GOOGLE_SCOPES = ["openid", "email", "profile"]


def _cfg(name: str, default: str = "") -> str:
    val = os.environ.get(name)
    return val.strip() if val and val.strip() else default


def is_configured() -> bool:
    """Google OAuth 是否就绪。"""
    return bool(_cfg("GOOGLE_CLIENT_ID") and _cfg("GOOGLE_CLIENT_SECRET") and _cfg("GOOGLE_REDIRECT_URI"))


def build_login_url(state: str) -> str:
    """构造 Google 授权 URL。"""
    if not is_configured():
        raise RuntimeError("Google OAuth 未配置")
    params = {
        "client_id": _cfg("GOOGLE_CLIENT_ID"),
        "redirect_uri": _cfg("GOOGLE_REDIRECT_URI"),
        "response_type": "code",
        "scope": " ".join(GOOGLE_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "state": state,
        "prompt": "consent",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def generate_state() -> str:
    """Generate a signed OAuth state value with a creation timestamp."""
    payload = f"{int(time.time())}.{secrets.token_urlsafe(24)}"
    signature = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{payload}.{encoded_signature}"


def _state_secret() -> bytes:
    # JWT_SECRET_KEY is loaded from the repository .env by app.__init__.
    # OAuth cannot be configured safely without the same server-side secret.
    value = _cfg("JWT_SECRET_KEY")
    if not value or value == "change-this-secret" or len(value) < 32:
        raise RuntimeError("JWT_SECRET_KEY 未配置或长度不足 32 个字符")
    return value.encode()


def validate_state(state: Optional[str], *, max_age_seconds: int = 600) -> bool:
    """Validate signature and age of an OAuth state value."""
    if not state:
        return False
    try:
        timestamp_text, nonce, supplied_signature = state.split(".", 2)
        timestamp = int(timestamp_text)
    except (TypeError, ValueError):
        return False
    age = int(time.time()) - timestamp
    if age < 0 or age > max_age_seconds or not nonce:
        return False
    payload = f"{timestamp_text}.{nonce}"
    expected = hmac.new(_state_secret(), payload.encode(), hashlib.sha256).digest()
    expected_signature = base64.urlsafe_b64encode(expected).decode().rstrip("=")
    return hmac.compare_digest(supplied_signature, expected_signature)


async def exchange_code(code: str) -> dict[str, Any]:
    """用授权码换 access_token。"""
    if not is_configured():
        raise RuntimeError("Google OAuth 未配置")
    data = {
        "code": code,
        "client_id": _cfg("GOOGLE_CLIENT_ID"),
        "client_secret": _cfg("GOOGLE_CLIENT_SECRET"),
        "redirect_uri": _cfg("GOOGLE_REDIRECT_URI"),
        "grant_type": "authorization_code",
    }
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(GOOGLE_TOKEN_URL, data=data)
    if r.status_code != 200:
        log.warning("Google token exchange failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"Google token exchange 失败: HTTP {r.status_code}")
    body = r.json()
    return body


async def fetch_userinfo(access_token: str) -> dict[str, Any]:
    """用 access_token 拉用户信息。"""
    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(GOOGLE_USERINFO_URL, headers=headers)
    if r.status_code != 200:
        log.warning("Google userinfo failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"Google userinfo 失败: HTTP {r.status_code}")
    return r.json()
