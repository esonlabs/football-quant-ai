"""第八阶段：用户中心 API 路由。"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth.dependencies import UserContext, get_current_user
from ..auth.usage_guard import get_usage_summary
from ..schemas.user import (
    BacktestHistoryItem,
    BacktestHistoryList,
    ExportedReport,
    ExportedReportList,
    OddsAnalysisDetail,
    OddsAnalysisHistoryItem,
    OddsAnalysisHistoryList,
    PredictionHistoryDetail,
    PredictionHistoryItem,
    PredictionHistoryListResponse,
    UsageSummary,
    UserProfile,
    UserProfileUpdate,
)
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(prefix="/user", tags=["user"])


# ---------------------------------------------------------------------------
# 资料
# ---------------------------------------------------------------------------
@router.get("/profile", response_model=UserProfile, summary="用户资料")
def get_profile(ctx: UserContext = Depends(get_current_user)) -> UserProfile:
    sub = user_storage.fetch_subscription_for_user(ctx.user_id)
    return UserProfile(
        user_id=ctx.user_id,
        email=ctx.email,
        name=ctx.name,
        avatar_url=ctx.avatar_url,
        role=ctx.role,
        plan_code=ctx.plan_code,
        subscription_status=ctx.subscription_status,
        current_period_end=(sub or {}).get("current_period_end"),
        created_at=None,
        last_login_at=None,
    )


@router.patch("/profile", response_model=UserProfile, summary="更新资料")
def update_profile(
    req: UserProfileUpdate,
    ctx: UserContext = Depends(get_current_user),
) -> UserProfile:
    user_storage.update_user_profile(
        user_id=ctx.user_id, name=req.name, avatar_url=req.avatar_url
    )
    return get_profile(ctx)


# ---------------------------------------------------------------------------
# 使用量
# ---------------------------------------------------------------------------
@router.get("/usage", response_model=UsageSummary, summary="今日使用量")
def get_usage(ctx: UserContext = Depends(get_current_user)) -> UsageSummary:
    return UsageSummary(**get_usage_summary(ctx))


# ---------------------------------------------------------------------------
# 预测历史
# ---------------------------------------------------------------------------
@router.get(
    "/predictions",
    response_model=PredictionHistoryListResponse,
    summary="预测历史",
)
def list_predictions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(get_current_user),
) -> PredictionHistoryListResponse:
    items, total = user_storage.list_prediction_history(
        user_id=ctx.user_id, limit=limit, offset=offset
    )
    return PredictionHistoryListResponse(
        items=[PredictionHistoryItem(**i) for i in items], total=total
    )


@router.get(
    "/predictions/{history_id}",
    response_model=PredictionHistoryDetail,
    summary="单条预测历史",
)
def get_prediction(
    history_id: str,
    ctx: UserContext = Depends(get_current_user),
) -> PredictionHistoryDetail:
    item = user_storage.fetch_prediction_history(history_id)
    if not item or item.get("user_id") != ctx.user_id:
        raise HTTPException(status_code=404, detail="未找到预测历史")
    return PredictionHistoryDetail(**item)


# ---------------------------------------------------------------------------
# 赔率分析历史
# ---------------------------------------------------------------------------
@router.get(
    "/odds-analyses",
    response_model=OddsAnalysisHistoryList,
    summary="赔率分析历史",
)
def list_odds_analyses(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(get_current_user),
) -> OddsAnalysisHistoryList:
    items, total = user_storage.list_odds_analysis_history(
        user_id=ctx.user_id, limit=limit, offset=offset
    )
    return OddsAnalysisHistoryList(
        items=[OddsAnalysisHistoryItem(**i) for i in items], total=total
    )


@router.get(
    "/odds-analyses/{analysis_id}",
    response_model=OddsAnalysisDetail,
    summary="单条赔率分析",
)
def get_odds_analysis(
    analysis_id: str,
    ctx: UserContext = Depends(get_current_user),
) -> OddsAnalysisDetail:
    item = user_storage.fetch_odds_analysis(analysis_id)
    if not item or item.get("user_id") != ctx.user_id:
        raise HTTPException(status_code=404, detail="未找到赔率分析")
    return OddsAnalysisDetail(**item)


# ---------------------------------------------------------------------------
# 回测历史
# ---------------------------------------------------------------------------
@router.get(
    "/backtests",
    response_model=BacktestHistoryList,
    summary="回测历史",
)
def list_backtests(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestHistoryList:
    items, total = user_storage.list_backtest_history(
        user_id=ctx.user_id, limit=limit, offset=offset
    )
    return BacktestHistoryList(
        items=[BacktestHistoryItem(**i) for i in items], total=total
    )


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
@router.get("/reports", response_model=ExportedReportList, summary="我的导出报告")
def list_reports(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=10000),
    ctx: UserContext = Depends(get_current_user),
) -> ExportedReportList:
    items, total = user_storage.list_exported_reports(
        user_id=ctx.user_id, limit=limit, offset=offset
    )
    return ExportedReportList(
        items=[ExportedReport(**i) for i in items], total=total
    )
