"""第八阶段：用户 / 资料 / 历史 / 报告 Pydantic schemas。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 资料
# ---------------------------------------------------------------------------
class UserProfileUpdate(BaseModel):
    name: Optional[str] = None
    avatar_url: Optional[str] = None


class UserProfile(BaseModel):
    user_id: str
    email: str
    name: str
    avatar_url: Optional[str] = None
    role: str
    plan_code: str
    subscription_status: str = "none"
    current_period_end: Optional[str] = None
    created_at: Optional[str] = None
    last_login_at: Optional[str] = None


# ---------------------------------------------------------------------------
# 使用量
# ---------------------------------------------------------------------------
class UsageSummary(BaseModel):
    prediction: dict[str, int]
    odds_analysis: dict[str, int]
    backtest: dict[str, int]


# ---------------------------------------------------------------------------
# 预测历史
# ---------------------------------------------------------------------------
class PredictionHistoryItem(BaseModel):
    history_id: str
    competition: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    match_date: Optional[str] = None
    home_win_probability: Optional[float] = None
    draw_probability: Optional[float] = None
    away_win_probability: Optional[float] = None
    confidence: Optional[str] = None
    explanation: Optional[str] = None
    created_at: Optional[str] = None


class PredictionHistoryListResponse(BaseModel):
    items: list[PredictionHistoryItem]
    total: int


class PredictionHistoryDetail(PredictionHistoryItem):
    user_id: str
    feature_summary: Optional[dict[str, Any]] = None
    enrichment_summary: Optional[dict[str, Any]] = None


# ---------------------------------------------------------------------------
# 赔率分析历史
# ---------------------------------------------------------------------------
class OddsAnalysisHistoryItem(BaseModel):
    analysis_id: str
    competition: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    match_date: Optional[str] = None
    odds_provider: Optional[str] = None
    home_odds: Optional[float] = None
    draw_odds: Optional[float] = None
    away_odds: Optional[float] = None
    explanation: Optional[str] = None
    created_at: Optional[str] = None


class OddsAnalysisHistoryList(BaseModel):
    items: list[OddsAnalysisHistoryItem]
    total: int


class OddsAnalysisDetail(OddsAnalysisHistoryItem):
    user_id: str
    model_probabilities: Optional[dict[str, Any]] = None
    ev: Optional[dict[str, Any]] = None
    kelly: Optional[dict[str, Any]] = None
    value_signal: Optional[dict[str, Any]] = None


# ---------------------------------------------------------------------------
# 回测历史
# ---------------------------------------------------------------------------
class BacktestHistoryItem(BaseModel):
    backtest_id: str
    run_id: Optional[str] = None
    competition: Optional[str] = None
    season_start: Optional[str] = None
    season_end: Optional[str] = None
    models: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    report_path: Optional[str] = None
    created_at: Optional[str] = None


class BacktestHistoryList(BaseModel):
    items: list[BacktestHistoryItem]
    total: int


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
class ExportedReport(BaseModel):
    report_id: str
    user_id: str
    report_type: str
    source_id: Optional[str] = None
    title: Optional[str] = None
    format: str
    file_path: str
    public_share_token: Optional[str] = None
    is_public: bool = False
    created_at: Optional[str] = None
    expires_at: Optional[str] = None


class ExportedReportList(BaseModel):
    items: list[ExportedReport]
    total: int
