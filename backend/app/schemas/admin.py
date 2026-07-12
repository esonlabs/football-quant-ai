"""第八阶段：管理后台 schemas。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 总览
# ---------------------------------------------------------------------------
class AdminUserCount(BaseModel):
    total: int
    free: int
    pro: int
    admin: int


class AdminUsageToday(BaseModel):
    predictions: int
    odds_analyses: int
    backtests: int
    report_exports: int


class AdminBilling(BaseModel):
    active_subscriptions: int
    monthly_recurring_revenue: float


class AdminProviders(BaseModel):
    api_calls_today: int
    estimated_cost_today: float


class AdminOverview(BaseModel):
    users: AdminUserCount
    usage_today: AdminUsageToday
    billing: AdminBilling
    providers: AdminProviders
    generated_at: str


# ---------------------------------------------------------------------------
# 用户管理
# ---------------------------------------------------------------------------
class AdminUser(BaseModel):
    user_id: str
    email: str
    name: Optional[str] = None
    role: str
    plan_code: str
    status: str
    subscription_status: str = "none"
    current_period_end: Optional[str] = None
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None


class AdminUserList(BaseModel):
    items: list[AdminUser]
    total: int


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    plan_code: Optional[str] = None
    status: Optional[str] = None


# ---------------------------------------------------------------------------
# 订阅
# ---------------------------------------------------------------------------
class AdminSubscription(BaseModel):
    subscription_id: str
    user_id: str
    plan_code: str
    provider: str
    status: str
    current_period_start: Optional[str] = None
    current_period_end: Optional[str] = None
    cancel_at_period_end: bool = False
    created_at: Optional[str] = None


class AdminSubscriptionList(BaseModel):
    items: list[AdminSubscription]
    total: int


# ---------------------------------------------------------------------------
# 使用量
# ---------------------------------------------------------------------------
class AdminUsageSeriesPoint(BaseModel):
    date: str
    count: int


class AdminUsage(BaseModel):
    today: AdminUsageToday
    series: dict[str, list[AdminUsageSeriesPoint]] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Billing events
# ---------------------------------------------------------------------------
class AdminBillingEvent(BaseModel):
    event_id: str
    provider: str
    event_type: str
    user_id: Optional[str] = None
    subscription_id: Optional[str] = None
    processed: bool
    error: Optional[str] = None
    created_at: Optional[str] = None


class AdminBillingEventList(BaseModel):
    items: list[AdminBillingEvent]
    total: int


# ---------------------------------------------------------------------------
# Provider cost
# ---------------------------------------------------------------------------
class AdminProviderCost(BaseModel):
    provider: str
    calls_today: int
    daily_limit: int
    estimated_cost_usd: float
    enabled: bool
    is_paid: bool
    cache_hit_rate: float
    note: Optional[str] = None


class AdminProviderCostList(BaseModel):
    items: list[AdminProviderCost]
    disclaimer: str


# ---------------------------------------------------------------------------
# System health
# ---------------------------------------------------------------------------
class AdminSystemHealth(BaseModel):
    database_connected: bool
    plan_seed_present: bool
    providers_configured: list[str] = Field(default_factory=list)
    google_oauth_configured: bool
    creem_configured: bool
    resend_configured: bool
    version: str
    note: Optional[str] = None


# ---------------------------------------------------------------------------
# Audit logs
# ---------------------------------------------------------------------------
class AdminAuditLog(BaseModel):
    admin_user_id: str
    action: str
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None
    created_at: Optional[str] = None


class AdminAuditLogList(BaseModel):
    items: list[AdminAuditLog]
    total: int
