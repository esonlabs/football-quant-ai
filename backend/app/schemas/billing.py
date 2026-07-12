"""第八阶段：计费 / Creem schemas。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 套餐
# ---------------------------------------------------------------------------
class PlanFeature(str):
    pass


class PlanPublic(BaseModel):
    plan_code: str
    name: str
    price_monthly: float
    price_yearly: float
    currency: str = "USD"
    features: list[str] = Field(default_factory=list)
    daily_prediction_limit: int = 0
    daily_odds_analysis_limit: int = 0
    daily_backtest_limit: int = 0
    can_export_pdf: bool = False
    can_access_backtest: bool = False
    can_access_admin: bool = False
    is_current: bool = False


class PlansResponse(BaseModel):
    plans: list[PlanPublic]
    configured: bool = True
    disclaimer: str = (
        "本系统所有结果仅为数据分析参考，不构成投注建议。"
    )


# ---------------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------------
class CheckoutRequest(BaseModel):
    plan_code: str
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutResponse(BaseModel):
    checkout_url: Optional[str] = None
    configured: bool = True
    provider: str = "creem"
    error: Optional[str] = None
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# 订阅
# ---------------------------------------------------------------------------
class SubscriptionPublic(BaseModel):
    subscription_id: str
    plan_code: str
    status: str
    current_period_start: Optional[str] = None
    current_period_end: Optional[str] = None
    cancel_at_period_end: bool = False
    provider: str = "creem"


# ---------------------------------------------------------------------------
# Webhook payload
# ---------------------------------------------------------------------------
class WebhookAck(BaseModel):
    ok: bool = True
    event_id: Optional[str] = None
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# 历史
# ---------------------------------------------------------------------------
class BillingHistoryItem(BaseModel):
    event_id: str
    provider: str
    event_type: str
    user_id: Optional[str] = None
    subscription_id: Optional[str] = None
    processed: bool = False
    error: Optional[str] = None
    created_at: Optional[str] = None


class BillingHistoryResponse(BaseModel):
    items: list[BillingHistoryItem]
    total: int
