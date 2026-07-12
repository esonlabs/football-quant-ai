"""Pydantic schemas for the Phase 6 odds / EV / Kelly module."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Supported odds providers
# ---------------------------------------------------------------------------
ODDS_PROVIDERS: tuple[str, ...] = (
    "manual",
    "market_average",
    "bet365",
    "pinnacle",
    "william_hill",
    "betway",
    "interwetten",
)


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------
class MarketOdds(BaseModel):
    home: Optional[float] = Field(default=None, description="主胜赔率（十进制）")
    draw: Optional[float] = Field(default=None, description="平局赔率（十进制）")
    away: Optional[float] = Field(default=None, description="客胜赔率（十进制）")


class OddsAnalyzeRequest(BaseModel):
    competition: str
    home_team: str
    away_team: str
    match_date: Optional[str] = None
    market_odds: Optional[MarketOdds] = None
    odds_provider: str = Field(default="market_average")
    kelly_multiplier: float = Field(default=0.25, ge=0.01, le=1.0)
    max_exposure: float = Field(default=0.02, ge=0.001, le=0.1)


class MatchOddsQuery(BaseModel):
    competition: str
    home_team: str
    away_team: str
    match_date: Optional[str] = None
    odds_provider: str = "market_average"


# ---------------------------------------------------------------------------
# Response pieces
# ---------------------------------------------------------------------------
class ImpliedProbabilities(BaseModel):
    raw: dict[str, Optional[float]]
    normalized: dict[str, Optional[float]]
    overround: Optional[float] = None
    market_margin: Optional[str] = None
    overround_status: str = "ok"  # "ok" / "abnormal" / "high_margin"


class EVResult(BaseModel):
    edge: Optional[float] = None
    ev: Optional[float] = None
    ev_percent: Optional[str] = None
    is_positive_ev: bool = False
    model_probability: Optional[float] = None
    market_odds: Optional[float] = None
    implied_probability: Optional[float] = None
    note: str = ""


class KellyResult(BaseModel):
    raw_kelly: float = 0.0
    fractional_kelly: float = 0.0
    capped_fraction: float = 0.0
    exposure_percent: str = "0.00%"
    risk_level: str = "none"  # none / low / medium / high / avoid
    note: str = ""


class ValueSignal(BaseModel):
    best_value_outcome: Optional[str] = None  # "H" / "D" / "A" / None
    signal_level: str = "no_signal"  # no_signal / weak_signal / moderate_signal / strong_signal / avoid
    reason: str = ""
    warnings: list[str] = Field(default_factory=list)


class OddsAnalyzeResponse(BaseModel):
    competition: str
    home_team: str
    away_team: str
    match_date: Optional[str] = None
    odds_provider: str
    odds_available: bool
    odds_source: str = ""  # "manual" / "database" / "unavailable"
    missing_odds_fields: list[str] = Field(default_factory=list)
    market_odds: MarketOdds
    market_odds_normalized: dict[str, Optional[float]] = Field(default_factory=dict)
    model_probabilities: dict[str, Optional[float]]
    confidence: Optional[str] = None
    implied_probabilities: Optional[ImpliedProbabilities] = None
    ev: dict[str, EVResult] = Field(default_factory=dict)
    kelly: dict[str, KellyResult] = Field(default_factory=dict)
    value_signal: Optional[ValueSignal] = None
    explanation: str = ""
    disclaimer: str = (
        "本结果仅为数据分析参考，不构成投注建议。"
        "Kelly 输出只称为理论资金暴露参考，不构成任何实操建议。"
        "历史回测结果不代表未来表现。"
    )
    warnings: list[str] = Field(default_factory=list)
    odds_quality: str = "ok"  # ok / abnormal / high_margin


class ProvidersResponse(BaseModel):
    providers: list[str]
    descriptions: dict[str, str] = Field(default_factory=dict)


class MatchOddsResponse(BaseModel):
    found: bool
    competition: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    match_date: Optional[str] = None
    odds_provider: str = "market_average"
    market_odds: MarketOdds
    raw_odds: dict[str, Optional[dict[str, Optional[float]]]] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    note: str = ""


class ValueReportResponse(BaseModel):
    report_markdown: str
    disclaimer: str
    run_id: Optional[str] = None
    generated_at: Optional[str] = None


class OddsHealthResponse(BaseModel):
    status: str
    service: str
    note: str
    extra: dict[str, Any] = Field(default_factory=dict)
