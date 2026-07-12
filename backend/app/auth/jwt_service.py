"""JWT 签发与解析。

使用 HS256 对称密钥（环境变量 JWT_SECRET_KEY）。生产建议：
- 替换为非对称 (RS256)；
- 加上刷新令牌机制；
- 短 access_token 寿命 + 长 refresh_token。

本阶段优先实现 access_token，并提供 `get_current_user` /
`get_optional_user` 依赖。
"""
from __future__ import annotations

import logging
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
def _resolve_jwt_secret() -> str:
    configured = os.environ.get("JWT_SECRET_KEY", "").strip()
    if configured and configured != "change-this-secret" and len(configured) >= 32:
        return configured
    # Never sign authentication tokens with a public, predictable fallback.
    # The generated development key intentionally changes on restart; stable
    # sessions require an explicitly configured strong secret.
    log.warning(
        "JWT_SECRET_KEY is missing or weak; generated a temporary key. "
        "Set a random value of at least 32 characters for persistent sessions."
    )
    return secrets.token_urlsafe(48)


JWT_SECRET_KEY: str = _resolve_jwt_secret()
JWT_ALGORITHM: str = os.environ.get("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.environ.get("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "43200")  # 30 天
)


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def create_access_token(
    *,
    user_id: str,
    role: str = "free",
    plan_code: str = "free",
    extra: Optional[dict[str, Any]] = None,
    expires_minutes: Optional[int] = None,
) -> str:
    """签发一个 access_token。"""
    exp_min = expires_minutes if expires_minutes is not None else JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    now = datetime.now(tz=timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "plan": plan_code,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=exp_min)).timestamp()),
    }
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token


def decode_access_token(token: str) -> dict[str, Any]:
    """解析 token，失败抛 jwt.PyJWTError 子类。"""
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])


def safe_decode(token: str) -> Optional[dict[str, Any]]:
    """不抛异常的解析。返回 payload 或 None。"""
    try:
        return decode_access_token(token)
    except Exception as exc:  # noqa: BLE001
        log.debug("JWT decode failed: %s", exc)
        return None


def token_expiry_seconds() -> int:
    """返回当前 access_token 寿命（秒），便于前端展示。"""
    return JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
