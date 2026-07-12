"""使用次数守卫（usage guard）。

使用类型：prediction / odds_analysis / backtest / report_export

限制规则：
- admin 视为无限制（limit=0 表示"无限"）
- 否则按 plans 表中 limit 字段判定
- 超限返回 429

副作用：成功调用后 `record_usage` 写入 usage_logs（在 route 内
显式调用以保持业务可见）。
"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any, Optional

from fastapi import HTTPException, status

from . import permissions
from .dependencies import UserContext
from ..user import user_storage

log = logging.getLogger(__name__)


USAGE_TYPE_PREDICTION = "prediction"
USAGE_TYPE_ODDS_ANALYSIS = "odds_analysis"
USAGE_TYPE_BACKTEST = "backtest"
USAGE_TYPE_REPORT_EXPORT = "report_export"
USAGE_TYPE_PROVIDER_SYNC = "provider_sync"

ALL_USAGE_TYPES = {
    USAGE_TYPE_PREDICTION,
    USAGE_TYPE_ODDS_ANALYSIS,
    USAGE_TYPE_BACKTEST,
    USAGE_TYPE_REPORT_EXPORT,
    USAGE_TYPE_PROVIDER_SYNC,
}


def _today_iso() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d")


def _resolve_limit(plan_code: str, usage_type: str) -> int:
    """从 plans 表读取每日上限；0 表示无限。"""
    try:
        plan = user_storage.fetch_plan(plan_code) or {}
    except Exception as exc:  # noqa: BLE001
        log.exception("fetch_plan failed: %s", exc)
        plan = {}
    key = {
        USAGE_TYPE_PREDICTION: "daily_prediction_limit",
        USAGE_TYPE_ODDS_ANALYSIS: "daily_odds_analysis_limit",
        USAGE_TYPE_BACKTEST: "daily_backtest_limit",
    }.get(usage_type)
    if not key:
        return 0
    try:
        return int(plan.get(key) or 0)
    except (TypeError, ValueError):
        return 0


def check_and_consume(
    *,
    user: UserContext,
    usage_type: str,
    resource_id: Optional[str] = None,
    endpoint: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> int:
    """检查是否还有剩余次数。如果有则消耗一次并返回剩余。

    Raises:
        HTTPException(401) 未登录
        HTTPException(403) 角色/套餐不允许该用法
        HTTPException(429) 次数超限
    """
    if usage_type not in ALL_USAGE_TYPES:
        log.warning("Unknown usage_type=%s, skipping guard", usage_type)
        return -1
    if not user.is_authenticated():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "请先登录后再使用该功能。", "code": "unauthenticated"},
        )
    if user.is_admin():
        # admin 无限制
        try:
            user_storage.record_usage(
                user_id=user.user_id,
                usage_type=usage_type,
                endpoint=endpoint,
                resource_id=resource_id,
                date_iso=_today_iso(),
                count=1,
                metadata=metadata,
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("record_usage failed: %s", exc)
        return -1

    if usage_type == USAGE_TYPE_BACKTEST and not user.is_pro():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": "回测系统仅对 Pro 用户开放。",
                "code": "pro_required",
            },
        )

    limit = _resolve_limit(user.plan_code, usage_type)
    if limit <= 0 and not (user.is_pro() and usage_type == USAGE_TYPE_BACKTEST):
        # 0 = 无限制；只有当 plan_code = free 且 usage_type=backtest 时
        # 才会在上面 pro_required 拦截；其他情况 0 表示无限。
        return -1

    used = user_storage.count_usage_today(
        user_id=user.user_id, usage_type=usage_type, date_iso=_today_iso()
    )
    if used >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": f"今日 {usage_type} 使用次数已达上限 ({limit})。",
                "code": "usage_limit_exceeded",
                "limit": limit,
                "used": used,
                "usage_type": usage_type,
            },
        )
    try:
        user_storage.record_usage(
            user_id=user.user_id,
            usage_type=usage_type,
            endpoint=endpoint,
            resource_id=resource_id,
            date_iso=_today_iso(),
            count=1,
            metadata=metadata,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("record_usage failed: %s", exc)
    return max(0, limit - used - 1)


def get_usage_summary(user: UserContext) -> dict[str, dict[str, int]]:
    """汇总用户今日 / 限额 / 剩余。"""
    out: dict[str, dict[str, int]] = {}
    for t in (USAGE_TYPE_PREDICTION, USAGE_TYPE_ODDS_ANALYSIS, USAGE_TYPE_BACKTEST):
        if not user.is_authenticated():
            out[t] = {"used_today": 0, "limit": 0, "remaining": 0}
            continue
        if user.is_admin():
            out[t] = {"used_today": 0, "limit": 0, "remaining": -1}
            continue
        limit = _resolve_limit(user.plan_code, t)
        used = user_storage.count_usage_today(
            user_id=user.user_id, usage_type=t, date_iso=_today_iso()
        )
        out[t] = {
            "used_today": used,
            "limit": limit,
            "remaining": -1 if limit <= 0 else max(0, limit - used),
        }
    return out
