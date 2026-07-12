"""第八阶段：认证相关 Pydantic schemas。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------------------
# 用户信息
# ---------------------------------------------------------------------------
class UserPublic(BaseModel):
    user_id: str
    email: str
    name: str
    avatar_url: Optional[str] = None
    role: str = "free"
    plan_code: str = "free"


class UserMeResponse(BaseModel):
    user_id: str
    email: str
    name: str
    avatar_url: Optional[str] = None
    role: str
    plan_code: str
    subscription_status: str = "none"
    current_period_end: Optional[str] = None
    usage: dict[str, dict[str, int]] = Field(default_factory=dict)
    needs_disclaimer_ack: bool = False
    disclaimer_acknowledged_version: Optional[str] = None
    current_disclaimer_version: str = "v1.0"


# ---------------------------------------------------------------------------
# Google OAuth
# ---------------------------------------------------------------------------
class GoogleLoginResponse(BaseModel):
    login_url: str
    configured: bool = True


class GoogleCallbackRequest(BaseModel):
    code: str
    state: Optional[str] = None


class GoogleCallbackResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# ---------------------------------------------------------------------------
# 免责声明
# ---------------------------------------------------------------------------
class DisclaimerAckRequest(BaseModel):
    disclaimer_version: str = "v1.0"


class DisclaimerStatus(BaseModel):
    requires_ack: bool
    current_version: str
    acknowledged_version: Optional[str] = None
    acknowledged_at: Optional[str] = None


# ---------------------------------------------------------------------------
# Logout / refresh
# ---------------------------------------------------------------------------
class LogoutResponse(BaseModel):
    ok: bool = True


class RefreshRequest(BaseModel):
    pass


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
