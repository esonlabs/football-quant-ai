"""第八阶段：管理后台 API 路由。全部依赖 require_admin_user。"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ..admin import admin_service, billing_admin, system_admin, usage_admin, user_admin
from ..auth.dependencies import UserContext, require_admin_user
from ..schemas.admin import (
    AdminAuditLog,
    AdminAuditLogList,
    AdminBilling,
    AdminBillingEvent,
    AdminBillingEventList,
    AdminOverview,
    AdminProviderCost,
    AdminProviderCostList,
    AdminSubscription,
    AdminSubscriptionList,
    AdminSystemHealth,
    AdminUsage,
    AdminUsageSeriesPoint,
    AdminUsageToday,
    AdminUser,
    AdminUserList,
    AdminUserUpdate,
)
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


def _audit(ctx: UserContext, action: str, target_type: Optional[str] = None, target_id: Optional[str] = None, metadata: Optional[dict] = None) -> None:
    try:
        user_storage.insert_audit_log(
            admin_user_id=ctx.user_id, action=action, target_type=target_type, target_id=target_id, metadata=metadata
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("audit log failed: %s", exc)


# ---------------------------------------------------------------------------
# 总览
# ---------------------------------------------------------------------------
@router.get("/overview", response_model=AdminOverview, summary="总览")
def overview(ctx: UserContext = Depends(require_admin_user)) -> AdminOverview:
    o = admin_service.build_overview()
    return AdminOverview(
        users=o["users"],
        usage_today=o["usage_today"],
        billing=o["billing"],
        providers=o["providers"],
        generated_at=o["generated_at"],
    )


# ---------------------------------------------------------------------------
# 用户管理
# ---------------------------------------------------------------------------
@router.get("/users", response_model=AdminUserList, summary="用户列表")
def list_users(
    role: Optional[str] = Query(None),
    plan_code: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(require_admin_user),
) -> AdminUserList:
    items, total = user_admin.list_users(
        role=role, plan_code=plan_code, search=search, limit=limit, offset=offset
    )
    return AdminUserList(
        items=[AdminUser(**i) for i in items], total=total
    )


@router.get("/users/{user_id}", response_model=AdminUser, summary="用户详情")
def get_user(user_id: str, ctx: UserContext = Depends(require_admin_user)) -> AdminUser:
    u = user_admin.get_user(user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    return AdminUser(**u)


@router.patch("/users/{user_id}", response_model=AdminUser, summary="更新用户")
def update_user(
    user_id: str,
    req: AdminUserUpdate,
    ctx: UserContext = Depends(require_admin_user),
) -> AdminUser:
    user_admin.update_user(user_id, role=req.role, plan_code=req.plan_code, status=req.status)
    _audit(ctx, action="update_user", target_type="user", target_id=user_id, metadata=req.model_dump())
    u = user_admin.get_user(user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    return AdminUser(**u)


# ---------------------------------------------------------------------------
# 订阅
# ---------------------------------------------------------------------------
@router.get("/subscriptions", response_model=AdminSubscriptionList, summary="订阅列表")
def list_subscriptions(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(require_admin_user),
) -> AdminSubscriptionList:
    items, total = billing_admin.list_subscriptions(limit=limit, offset=offset)
    return AdminSubscriptionList(items=[AdminSubscription(**i) for i in items], total=total)


# ---------------------------------------------------------------------------
# 使用量
# ---------------------------------------------------------------------------
@router.get("/usage", response_model=AdminUsage, summary="使用量统计")
def usage(ctx: UserContext = Depends(require_admin_user)) -> AdminUsage:
    today = usage_admin.usage_today()
    series = usage_admin.usage_series(days=14)
    return AdminUsage(
        today=AdminUsageToday(
            predictions=int(today.get("prediction") or 0),
            odds_analyses=int(today.get("odds_analysis") or 0),
            backtests=int(today.get("backtest") or 0),
            report_exports=int(today.get("report_export") or 0),
        ),
        series={
            k: [AdminUsageSeriesPoint(**p) for p in v] for k, v in series.items()
        },
    )


# ---------------------------------------------------------------------------
# Billing events
# ---------------------------------------------------------------------------
@router.get("/billing-events", response_model=AdminBillingEventList, summary="计费事件")
def billing_events(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(require_admin_user),
) -> AdminBillingEventList:
    items, total = billing_admin.list_billing_events(limit=limit, offset=offset)
    return AdminBillingEventList(
        items=[
            AdminBillingEvent(
                event_id=i["event_id"],
                provider=i["provider"],
                event_type=i["event_type"],
                user_id=i.get("user_id"),
                subscription_id=i.get("subscription_id"),
                processed=i["processed"],
                error=i.get("error"),
                created_at=i.get("created_at"),
            )
            for i in items
        ],
        total=total,
    )


# ---------------------------------------------------------------------------
# Provider cost
# ---------------------------------------------------------------------------
@router.get("/provider-costs", response_model=AdminProviderCostList, summary="Provider 成本估算")
def provider_costs(ctx: UserContext = Depends(require_admin_user)) -> AdminProviderCostList:
    items = system_admin.provider_costs()
    return AdminProviderCostList(
        items=[AdminProviderCost(**i) for i in items],
        disclaimer="成本估算仅供参考，真实账单以 Provider 后台为准。",
    )


# ---------------------------------------------------------------------------
# System health
# ---------------------------------------------------------------------------
@router.get("/system-health", response_model=AdminSystemHealth, summary="系统健康")
def system_health(ctx: UserContext = Depends(require_admin_user)) -> AdminSystemHealth:
    h = system_admin.system_health()
    return AdminSystemHealth(**h)


# ---------------------------------------------------------------------------
# Audit logs
# ---------------------------------------------------------------------------
@router.get("/audit-logs", response_model=AdminAuditLogList, summary="管理操作审计")
def audit_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(require_admin_user),
) -> AdminAuditLogList:
    rows = user_storage.list_audit_logs(limit=limit, offset=offset)
    return AdminAuditLogList(items=[AdminAuditLog(**r) for r in rows], total=len(rows))
