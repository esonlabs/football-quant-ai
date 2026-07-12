"""第八阶段：计费 API 路由。"""
from __future__ import annotations

import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth.dependencies import UserContext, get_current_user
from ..billing import creem_client, plan_service, subscription_service
from ..schemas.billing import (
    BillingHistoryItem,
    BillingHistoryResponse,
    CheckoutRequest,
    CheckoutResponse,
    PlansResponse,
    PlanPublic,
    SubscriptionPublic,
)
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(prefix="/billing", tags=["billing"])


# ---------------------------------------------------------------------------
# 套餐
# ---------------------------------------------------------------------------
@router.get("/plans", response_model=PlansResponse, summary="列出所有套餐")
def list_plans(ctx: UserContext = Depends(get_current_user)) -> PlansResponse:
    plans = plan_service.list_plans()
    out: list[PlanPublic] = []
    for p in plans:
        price = plan_service.get_display_price(p["plan_code"])
        features: list[str] = []
        if p["daily_prediction_limit"] > 0:
            features.append(f"每日 {p['daily_prediction_limit']} 次预测")
        if p["daily_odds_analysis_limit"] > 0:
            features.append(f"每日 {p['daily_odds_analysis_limit']} 次赔率分析")
        if p["daily_backtest_limit"] > 0:
            features.append(f"每日 {p['daily_backtest_limit']} 次回测")
        if p["can_access_backtest"]:
            features.append("回测系统")
        if p["can_export_pdf"]:
            features.append("PDF / Markdown 报告导出")
        if p["can_access_enrichment"] in (True, "true", 1):
            features.append("增强数据（伤停/阵容/实时赔率/xG）")
        if p["can_access_admin"]:
            features.append("管理后台")
        out.append(
            PlanPublic(
                plan_code=p["plan_code"],
                name=p["plan_name"],
                price_monthly=price["monthly"],
                price_yearly=price["yearly"],
                currency=price["currency"],
                features=features,
                daily_prediction_limit=p["daily_prediction_limit"],
                daily_odds_analysis_limit=p["daily_odds_analysis_limit"],
                daily_backtest_limit=p["daily_backtest_limit"],
                can_export_pdf=bool(p["can_export_pdf"]),
                can_access_backtest=bool(p["can_access_backtest"]),
                can_access_admin=bool(p["can_access_admin"]),
                is_current=(p["plan_code"] == ctx.plan_code),
            )
        )
    return PlansResponse(
        plans=out,
        configured=creem_client.is_configured(),
        disclaimer="本系统所有结果仅为数据分析参考，不构成投注建议。",
    )


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
@router.post("/checkout", response_model=CheckoutResponse, summary="创建 Creem Checkout Session")
async def create_checkout(
    req: CheckoutRequest,
    ctx: UserContext = Depends(get_current_user),
) -> CheckoutResponse:
    if not creem_client.is_configured():
        return CheckoutResponse(
            checkout_url=None,
            configured=False,
            error="payment_not_configured",
            note="支付服务暂未启用，请稍后再试。",
        )
    if req.plan_code not in {"pro_monthly", "pro_yearly"}:
        raise HTTPException(status_code=400, detail="plan_code 非法")
    try:
        result = await creem_client.create_checkout_session(
            plan_code=req.plan_code,
            user_id=ctx.user_id,
            success_url=req.success_url,
            cancel_url=req.cancel_url,
        )
    except RuntimeError as exc:
        log.exception("Creem checkout failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))
    return CheckoutResponse(
        checkout_url=result.get("checkout_url"),
        configured=True,
        provider="creem",
    )


# ---------------------------------------------------------------------------
# 订阅状态
# ---------------------------------------------------------------------------
@router.get("/subscription", response_model=Optional[SubscriptionPublic], summary="当前用户订阅")
def get_subscription(ctx: UserContext = Depends(get_current_user)) -> Optional[SubscriptionPublic]:
    sub = user_storage.fetch_subscription_for_user(ctx.user_id)
    if not sub:
        return None
    return SubscriptionPublic(
        subscription_id=sub["subscription_id"],
        plan_code=sub["plan_code"],
        status=sub["status"],
        current_period_start=sub.get("current_period_start"),
        current_period_end=sub.get("current_period_end"),
        cancel_at_period_end=bool(sub.get("cancel_at_period_end")),
        provider=sub.get("provider") or "creem",
    )


@router.post("/cancel", response_model=SubscriptionPublic, summary="取消订阅")
async def cancel_subscription(
    ctx: UserContext = Depends(get_current_user),
) -> SubscriptionPublic:
    sub = user_storage.fetch_subscription_for_user(ctx.user_id)
    if not sub:
        raise HTTPException(status_code=404, detail="未找到订阅")
    if not creem_client.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="支付服务未配置，请联系管理员处理。",
        )
    if sub.get("provider_subscription_id"):
        try:
            await creem_client.cancel_subscription(sub["provider_subscription_id"])
        except RuntimeError as exc:
            log.warning("Creem cancel failed: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc))
    # 标记 cancel_at_period_end
    user_storage.upsert_subscription(
        subscription_id=sub["subscription_id"],
        user_id=sub["user_id"],
        plan_code=sub["plan_code"],
        provider=sub["provider"],
        provider_customer_id=sub.get("provider_customer_id"),
        provider_subscription_id=sub.get("provider_subscription_id"),
        status=sub["status"],
        current_period_start=sub.get("current_period_start"),
        current_period_end=sub.get("current_period_end"),
        cancel_at_period_end=True,
    )
    sub2 = user_storage.fetch_subscription_for_user(ctx.user_id) or sub
    return SubscriptionPublic(
        subscription_id=sub2["subscription_id"],
        plan_code=sub2["plan_code"],
        status=sub2["status"],
        current_period_start=sub2.get("current_period_start"),
        current_period_end=sub2.get("current_period_end"),
        cancel_at_period_end=bool(sub2.get("cancel_at_period_end")),
        provider=sub2.get("provider") or "creem",
    )


@router.get("/history", response_model=BillingHistoryResponse, summary="计费事件历史")
def billing_history(
    limit: int = 50,
    offset: int = 0,
    ctx: UserContext = Depends(get_current_user),
) -> BillingHistoryResponse:
    rows = user_storage.list_billing_events(limit=limit, offset=offset)
    items = [
        BillingHistoryItem(
            event_id=r["event_id"],
            provider=r["provider"],
            event_type=r["event_type"],
            user_id=r.get("user_id"),
            subscription_id=r.get("subscription_id"),
            processed=r["processed"],
            error=r.get("error"),
            created_at=r.get("created_at"),
        )
        for r in rows
    ]
    return BillingHistoryResponse(items=items, total=len(items))
