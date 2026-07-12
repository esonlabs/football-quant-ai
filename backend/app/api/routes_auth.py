"""第八阶段：认证 API 路由。"""
from __future__ import annotations

import logging
import os
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..auth import auth_service, google_oauth, jwt_service
from ..auth.dependencies import (
    UserContext,
    get_current_user,
    get_optional_user,
)
from ..core.config import API_BASE_URL
from ..schemas.auth import (
    DisclaimerAckRequest,
    DisclaimerStatus,
    GoogleCallbackRequest,
    GoogleCallbackResponse,
    GoogleLoginResponse,
    LogoutResponse,
    RefreshResponse,
    UserMeResponse,
)
from ..user import user_storage
from .schemas_helpers import user_to_me_response

log = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

# 当前免责声明版本
DISCLAIMER_VERSION: str = os.environ.get("DISCLAIMER_VERSION", "v1.0")


# ---------------------------------------------------------------------------
# Google OAuth
# ---------------------------------------------------------------------------
@router.get("/google/login", response_model=GoogleLoginResponse, summary="获取 Google 登录 URL")
def google_login() -> GoogleLoginResponse:
    if not google_oauth.is_configured():
        return GoogleLoginResponse(login_url="", configured=False)
    state = google_oauth.generate_state()
    url = google_oauth.build_login_url(state=state)
    return GoogleLoginResponse(login_url=url, configured=True)


@router.get("/google/callback", summary="Google 登录回调（直接由浏览器跳入）")
async def google_callback_get(
    code: str,
    state: Optional[str] = None,
) -> GoogleCallbackResponse:
    """浏览器通过 Google 跳到这里。

    本阶段为了便于本地开发，这里直接返回 JSON。
    前端可在该地址加一个 /auth/callback/google 页面，用 `fetch`
    拿到 JSON 后存 token + 跳转。也可让后端直接 302 到前端。
    """
    if not google_oauth.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth 未配置",
        )
    try:
        result = await auth_service.login_or_register_with_google(code=code, state=state)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return GoogleCallbackResponse(**result)


@router.post("/google/callback", response_model=GoogleCallbackResponse, summary="Google 登录回调（前端用）")
async def google_callback_post(req: GoogleCallbackRequest) -> GoogleCallbackResponse:
    if not google_oauth.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth 未配置",
        )
    try:
        result = await auth_service.login_or_register_with_google(code=req.code, state=req.state)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return GoogleCallbackResponse(**result)


# ---------------------------------------------------------------------------
# 当前用户
# ---------------------------------------------------------------------------
@router.get("/me", response_model=UserMeResponse, summary="当前用户信息 + 使用量")
def me(ctx: UserContext = Depends(get_optional_user)) -> UserMeResponse:
    if not ctx.is_authenticated():
        # 未登录返回最小骨架，不抛 401
        return UserMeResponse(
            user_id="",
            email="",
            name="",
            avatar_url=None,
            role="guest",
            plan_code="free",
            subscription_status="none",
            current_period_end=None,
            usage={
                "prediction": {"used_today": 0, "limit": 0, "remaining": 0},
                "odds_analysis": {"used_today": 0, "limit": 0, "remaining": 0},
                "backtest": {"used_today": 0, "limit": 0, "remaining": 0},
            },
            needs_disclaimer_ack=False,
            current_disclaimer_version=DISCLAIMER_VERSION,
        )
    from ..auth.usage_guard import get_usage_summary
    usage = get_usage_summary(ctx)
    ack = user_storage.fetch_disclaimer_ack(ctx.user_id, DISCLAIMER_VERSION)
    needs_ack = ack is None and os.environ.get("REQUIRE_DISCLAIMER_ACK", "true").lower() == "true"
    return UserMeResponse(
        user_id=ctx.user_id,
        email=ctx.email,
        name=ctx.name,
        avatar_url=ctx.avatar_url,
        role=ctx.role,
        plan_code=ctx.plan_code,
        subscription_status=ctx.subscription_status,
        current_period_end=ctx.current_period_end,
        usage=usage,
        needs_disclaimer_ack=needs_ack,
        disclaimer_acknowledged_version=ack.get("disclaimer_version") if ack else None,
        current_disclaimer_version=DISCLAIMER_VERSION,
    )


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------
@router.post("/logout", response_model=LogoutResponse, summary="登出（前端清 token）")
def logout() -> LogoutResponse:
    # 无状态：前端清 localStorage / cookie
    return LogoutResponse(ok=True)


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------
@router.post("/refresh", response_model=RefreshResponse, summary="刷新 token")
def refresh(ctx: UserContext = Depends(get_current_user)) -> RefreshResponse:
    token = jwt_service.create_access_token(
        user_id=ctx.user_id, role=ctx.role, plan_code=ctx.plan_code,
    )
    return RefreshResponse(access_token=token)


# ---------------------------------------------------------------------------
# Disclaimer
# ---------------------------------------------------------------------------
@router.post(
    "/disclaimer/ack",
    response_model=DisclaimerStatus,
    summary="确认免责声明",
)
def ack_disclaimer(
    req: DisclaimerAckRequest,
    request: Request,
    ctx: UserContext = Depends(get_current_user),
) -> DisclaimerStatus:
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    auth_service.record_disclaimer_ack(
        user_id=ctx.user_id,
        version=req.disclaimer_version,
        ip_address=ip,
        user_agent=ua,
    )
    return DisclaimerStatus(
        requires_ack=False,
        current_version=req.disclaimer_version,
        acknowledged_version=req.disclaimer_version,
        acknowledged_at=user_storage.fetch_disclaimer_ack(ctx.user_id, req.disclaimer_version).get(
            "acknowledged_at"
        ),
    )


@router.get(
    "/disclaimer/status",
    response_model=DisclaimerStatus,
    summary="查询免责声明确认状态",
)
def disclaimer_status(ctx: UserContext = Depends(get_optional_user)) -> DisclaimerStatus:
    if not ctx.is_authenticated():
        return DisclaimerStatus(
            requires_ack=False,
            current_version=DISCLAIMER_VERSION,
            acknowledged_version=None,
            acknowledged_at=None,
        )
    s = auth_service.get_disclaimer_status(ctx.user_id, DISCLAIMER_VERSION)
    return DisclaimerStatus(**s)
