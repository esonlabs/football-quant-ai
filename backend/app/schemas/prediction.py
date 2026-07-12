"""Pydantic schemas for predictions."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class ScoreProbability(BaseModel):
    score: str  # "1-0" / "2-2" etc.
    probability: float


class ModelOutcomeProb(BaseModel):
    """Three-way probability output of a single model."""
    home_win: float
    draw: float
    away_win: float


class PredictRequest(BaseModel):
    competition: str = Field(..., min_length=1, max_length=100, description="赛事名，如 'Premier League'")
    home_team: str = Field(..., min_length=1, max_length=100, description="主队名")
    away_team: str = Field(..., min_length=1, max_length=100, description="客队名")
    match_date: Optional[str] = Field(
        default=None,
        description="比赛日期 (YYYY-MM-DD)，可选。用于选择时间窗口",
    )
    max_goals: int = Field(
        default=6,
        ge=1, le=10,
        description="Poisson 比分矩阵的最大进球数（0..max_goals 平方矩阵）",
    )

    @field_validator("competition", "home_team", "away_team")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("字段不能为空")
        return value

    @model_validator(mode="after")
    def validate_distinct_teams(self):
        if self.home_team.casefold() == self.away_team.casefold():
            raise ValueError("主队和客队不能相同")
        return self


# ---------------------------------------------------------------------------
# 第四阶段新增：特征工程相关结构
# ---------------------------------------------------------------------------
class FeatureSummary(BaseModel):
    """特征摘要（供前端展示）。"""
    home_last_5_form: Optional[str] = None
    away_last_5_form: Optional[str] = None
    home_last_10_form: Optional[str] = None
    away_last_10_form: Optional[str] = None
    home_points_per_match_last_5: Optional[float] = None
    away_points_per_match_last_5: Optional[float] = None
    home_goals_for_per_match_last_5: Optional[float] = None
    away_goals_for_per_match_last_5: Optional[float] = None
    home_goals_against_per_match_last_5: Optional[float] = None
    away_goals_against_per_match_last_5: Optional[float] = None
    home_win_rate_last_5: Optional[float] = None
    away_win_rate_last_5: Optional[float] = None
    home_volatility: Optional[float] = None
    away_volatility: Optional[float] = None
    home_decay_elo: Optional[float] = None
    away_decay_elo: Optional[float] = None
    decay_elo_gap: Optional[float] = None
    home_elo: Optional[float] = None
    away_elo: Optional[float] = None
    home_away_strength_gap: Optional[float] = None
    form_volatility_gap: Optional[float] = None
    half_life_days: Optional[float] = None


class ProbabilityAdjustment(BaseModel):
    """特征层概率修正。"""
    before_adjustment: ModelOutcomeProb
    after_adjustment: ModelOutcomeProb
    max_probability_shift: float
    adjustment_score: Optional[float] = None
    adjustment_reason: str
    adjustment_applied: bool


class FeatureQuality(BaseModel):
    """数据完备性元数据。"""
    home_matches_available: int
    away_matches_available: int
    has_xg: bool
    has_shots: bool
    has_corners: bool
    has_cards: bool
    missing_feature_groups: list[str] = Field(default_factory=list)


class DoubleChance(BaseModel):
    home_or_draw: float  # 1X
    away_or_draw: float  # X2
    home_or_away: float  # 12


class BothTeamsToScore(BaseModel):
    yes: float
    no: float


class OverUnderThreshold(BaseModel):
    over: float
    under: float


class OverUnderGoals(BaseModel):
    ou0_5: OverUnderThreshold
    ou1_5: OverUnderThreshold
    ou2_5: OverUnderThreshold
    ou3_5: OverUnderThreshold


class DrawNoBet(BaseModel):
    home_win: float
    away_win: float


class CleanSheet(BaseModel):
    home: float
    away: float


class WinToNil(BaseModel):
    home: float
    away: float


class BettingMarkets(BaseModel):
    double_chance: DoubleChance
    both_teams_to_score: BothTeamsToScore
    over_under_goals: OverUnderGoals
    draw_no_bet: DrawNoBet
    clean_sheet: CleanSheet
    win_to_nil: WinToNil


class BookmakerOddsComparisonRow(BaseModel):
    bookmaker: str
    provider: str
    home_odds: float
    draw_odds: float
    away_odds: float
    raw_implied_probabilities: dict[str, float]
    implied_probabilities: dict[str, float]
    edges: dict[str, float]
    best_edge_outcome: str
    best_edge: float
    overround: float
    odds_timestamp: Optional[str] = None
    match_date: Optional[str] = None
    source_note: str = ""


class OddsComparison(BaseModel):
    available: bool
    rows: list[BookmakerOddsComparisonRow] = Field(default_factory=list)
    source_count: int = 0
    sources: list[str] = Field(default_factory=list)
    refresh_enabled: bool = False
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str


class PredictResponse(BaseModel):
    competition: str
    home_team: str
    away_team: str
    match_date: Optional[str] = None
    home_win_probability: float
    draw_probability: float
    away_win_probability: float
    expected_goals_home: float
    expected_goals_away: float
    top_scores: list[ScoreProbability]
    model_breakdown: dict[str, ModelOutcomeProb]
    confidence: str  # low / medium / high
    explanation: str
    disclaimer: str
    home_elo: Optional[float] = None
    away_elo: Optional[float] = None
    home_match_count: Optional[int] = None
    away_match_count: Optional[int] = None
    league_avg_home_goals: Optional[float] = None
    league_avg_away_goals: Optional[float] = None
    data_quality_note: Optional[str] = None
    # 第四阶段字段（向后兼容：全部 Optional + 默认值）
    feature_summary: Optional[FeatureSummary] = None
    probability_adjustment: Optional[ProbabilityAdjustment] = None
    feature_quality: Optional[FeatureQuality] = None
    feature_explanation: Optional[str] = None
    feature_payload: Optional[dict[str, Any]] = None
    # 第七阶段：增强数据摘要 / 修正 / 质量
    enrichment_summary: Optional["EnrichmentSummary"] = None
    enrichment_adjustment: Optional["EnrichmentAdjustment"] = None
    enrichment_quality: Optional["EnrichmentQuality"] = None
    betting_markets: Optional[BettingMarkets] = None
    odds_comparison: Optional[OddsComparison] = None


class EnrichmentSummary(BaseModel):
    state_version: str = ""
    model: str = ""
    temperature: Optional[float] = None
    value_signal: Optional[str] = None
    home_edge: Optional[float] = None
    draw_edge: Optional[float] = None
    away_edge: Optional[float] = None
    home_ev: Optional[float] = None
    draw_ev: Optional[float] = None
    away_ev: Optional[float] = None
    has_injuries: bool = False
    has_lineups: bool = False
    has_live_odds: bool = False
    has_xg: bool = False
    home_injury_count: Optional[int] = None
    away_injury_count: Optional[int] = None
    home_key_player_out_count: Optional[int] = None
    away_key_player_out_count: Optional[int] = None
    home_formation: Optional[str] = None
    away_formation: Optional[str] = None
    home_recent_xg_for: Optional[float] = None
    away_recent_xg_for: Optional[float] = None
    live_market_home_probability: Optional[float] = None
    live_market_draw_probability: Optional[float] = None
    live_market_away_probability: Optional[float] = None
    note: str = ""


class EnrichmentAdjustment(BaseModel):
    before_enrichment: ModelOutcomeProb
    after_enrichment: ModelOutcomeProb
    max_enhancement_probability_shift: float = 0.04
    adjustment_score: Optional[float] = None
    adjustment_reason: str = ""


class EnrichmentQuality(BaseModel):
    providers_used: list[str] = []
    missing_groups: list[str] = []
    data_freshness: str = "unknown"
    last_updated: Optional[str] = None
    note: str = ""
