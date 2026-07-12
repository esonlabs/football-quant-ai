"""Pydantic schemas for the Phase 5 backtesting system.

All fields are typed for FastAPI consumption; values that can be
absent (e.g. skipped matches, optional metrics) are Optional with
sensible defaults. Schemas are intentionally simple — the heavy
computation lives in `backend/app/backtesting/`.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Supported model / calibration identifiers
# ---------------------------------------------------------------------------
SUPPORTED_MODELS: tuple[str, ...] = (
    "elo",
    "poisson",
    "dixon_coles",
    "ensemble",
    "adaptive_ensemble",
    "feature_adjusted_ensemble",
)
SUPPORTED_CALIBRATION_METHODS: tuple[str, ...] = (
    "none",
    "temperature_scaling",
    "isotonic_regression",
    "platt_scaling",
)


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------
class BacktestRunRequest(BaseModel):
    competition: str = Field(..., description="赛事名，如 'Premier League'")
    season_start: str = Field(..., description="起始赛季，如 '2018-2019'")
    season_end: str = Field(..., description="结束赛季，如 '2023-2024'")
    models: list[str] = Field(
        default_factory=lambda: ["ensemble", "adaptive_ensemble"],
        description=(
            "参与回测的模型 ID 列表。支持的 ID 见 SUPPORTED_MODELS。"
        ),
    )
    min_training_matches: int = Field(
        default=100, ge=10, le=5000,
        description="对每场回测比赛，赛前可用历史比赛最少需要多少场",
    )
    calibration_method: str = Field(
        default="none",
        description=(
            "可选概率校准方法。支持的 ID 见 SUPPORTED_CALIBRATION_METHODS。"
            "默认 'none' 表示不校准、只评估。"
        ),
    )
    calibration_train_fraction: float = Field(
        default=0.5, ge=0.1, le=0.9,
        description=(
            "校准器训练集在回测结果中所占比例（按时间先后）。"
            "校准器只能用早期数据，绝不能看测试集的未来信息。"
        ),
    )
    notes: Optional[str] = Field(default=None, description="可选备注")

    def normalized_models(self) -> list[str]:
        return [m for m in self.models if m in SUPPORTED_MODELS]


# ---------------------------------------------------------------------------
# Per-prediction result
# ---------------------------------------------------------------------------
class BacktestPrediction(BaseModel):
    run_id: str
    model_name: str
    competition: str
    season: Optional[str] = None
    match_date: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    actual_result: Optional[str] = None  # 'H' / 'D' / 'A'
    predicted_result: Optional[str] = None
    home_win_probability: Optional[float] = None
    draw_probability: Optional[float] = None
    away_win_probability: Optional[float] = None
    is_correct: Optional[bool] = None
    log_loss: Optional[float] = None
    brier_score: Optional[float] = None
    training_matches_used: int = 0
    data_quality: Optional[str] = None
    skipped: bool = False
    skipped_reason: Optional[str] = None
    # Phase 6：赔率 / EV / Kelly
    home_odds: Optional[float] = None
    draw_odds: Optional[float] = None
    away_odds: Optional[float] = None
    overround: Optional[float] = None
    raw_implied_home: Optional[float] = None
    raw_implied_draw: Optional[float] = None
    raw_implied_away: Optional[float] = None
    normalized_implied_home: Optional[float] = None
    normalized_implied_draw: Optional[float] = None
    normalized_implied_away: Optional[float] = None
    home_edge: Optional[float] = None
    draw_edge: Optional[float] = None
    away_edge: Optional[float] = None
    home_ev: Optional[float] = None
    draw_ev: Optional[float] = None
    away_ev: Optional[float] = None
    home_kelly_fraction: Optional[float] = None
    draw_kelly_fraction: Optional[float] = None
    away_kelly_fraction: Optional[float] = None
    best_value_outcome: Optional[str] = None
    signal_level: Optional[str] = None
    risk_level: Optional[str] = None
    created_at: Optional[str] = None


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
class BacktestMetric(BaseModel):
    run_id: str
    model_name: str
    total_matches: int
    tested_matches: int
    skipped_matches: int
    accuracy: Optional[float] = None
    home_win_accuracy: Optional[float] = None
    draw_accuracy: Optional[float] = None
    away_win_accuracy: Optional[float] = None
    log_loss: Optional[float] = None
    brier_score: Optional[float] = None
    ranked_probability_score: Optional[float] = None
    expected_calibration_error: Optional[float] = None
    maximum_calibration_error: Optional[float] = None
    # 按赛果类型
    home_win_count: int = 0
    draw_count: int = 0
    away_win_count: int = 0
    home_win_hit_rate: Optional[float] = None
    draw_hit_rate: Optional[float] = None
    away_win_hit_rate: Optional[float] = None
    home_win_average_probability: Optional[float] = None
    draw_average_probability: Optional[float] = None
    away_win_average_probability: Optional[float] = None
    average_confidence: Optional[float] = None
    overconfidence_gap: Optional[float] = None
    created_at: Optional[str] = None


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
class CalibrationBucket(BaseModel):
    bucket: str
    lower: float
    upper: float
    match_count: int
    average_confidence: Optional[float] = None
    actual_accuracy: Optional[float] = None
    calibration_gap: Optional[float] = None


class CalibrationResult(BaseModel):
    run_id: str
    model_name: str
    calibration_method: str
    enabled: bool
    note: str
    before: dict[str, Optional[float]] = Field(default_factory=dict)
    after: dict[str, Optional[float]] = Field(default_factory=dict)
    buckets_before: list[CalibrationBucket] = Field(default_factory=list)
    buckets_after: list[CalibrationBucket] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Model comparison
# ---------------------------------------------------------------------------
class ModelComparison(BaseModel):
    run_id: str
    model_name: str
    tested_matches: int
    accuracy: Optional[float] = None
    log_loss: Optional[float] = None
    brier_score: Optional[float] = None
    expected_calibration_error: Optional[float] = None
    home_win_hit_rate: Optional[float] = None
    draw_hit_rate: Optional[float] = None
    away_win_hit_rate: Optional[float] = None
    average_confidence: Optional[float] = None
    overconfidence_gap: Optional[float] = None
    best_model_by_log_loss: bool = False
    best_model_by_accuracy: bool = False
    best_model_by_brier: bool = False
    note: str = ""


# ---------------------------------------------------------------------------
# Run metadata
# ---------------------------------------------------------------------------
class BacktestRunInfo(BaseModel):
    run_id: str
    competition: str
    season_start: str
    season_end: str
    models: list[str]
    min_training_matches: int
    calibration_method: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    status: str
    total_candidate_matches: int = 0
    tested_matches: int = 0
    skipped_matches: int = 0
    best_model_by_log_loss: Optional[str] = None
    report_path: Optional[str] = None
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# API responses
# ---------------------------------------------------------------------------
class BacktestRunResponse(BaseModel):
    run_id: str
    status: str
    total_candidate_matches: int
    tested_matches: int
    skipped_matches: int
    best_model_by_log_loss: Optional[str] = None
    best_model_by_accuracy: Optional[str] = None
    best_model_by_brier: Optional[str] = None
    report_path: Optional[str] = None
    disclaimer: str
    note: Optional[str] = None


class BacktestPredictionsResponse(BaseModel):
    run_id: str
    items: list[BacktestPrediction]
    total: int
    limit: int
    offset: int


class BacktestMetricsResponse(BaseModel):
    run_id: str
    metrics: list[BacktestMetric]


class BacktestComparisonResponse(BaseModel):
    run_id: str
    comparison: list[ModelComparison]
    best_model_by_log_loss: Optional[str] = None
    best_model_by_accuracy: Optional[str] = None
    best_model_by_brier: Optional[str] = None
    note: str


class BacktestCalibrationResponse(BaseModel):
    run_id: str
    calibrations: list[CalibrationResult]


class BacktestReportResponse(BaseModel):
    run_id: str
    report_markdown: str
    disclaimer: str


class BacktestRunsListResponse(BaseModel):
    items: list[BacktestRunInfo]
    total: int


# ---------------------------------------------------------------------------
# Misc helper
# ---------------------------------------------------------------------------
class BacktestHealthResponse(BaseModel):
    status: str
    service: str
    note: str
    extra: dict[str, Any] = Field(default_factory=dict)
