"""Phase 8 通用响应辅助。"""
from __future__ import annotations

from typing import Optional

from ..auth.dependencies import UserContext
from ..schemas.auth import UserMeResponse


def user_to_me_response(ctx: UserContext, *, usage: dict, current_version: str, needs_ack: bool, ack_version: Optional[str]) -> UserMeResponse:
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
        disclaimer_acknowledged_version=ack_version,
        current_disclaimer_version=current_version,
    )
