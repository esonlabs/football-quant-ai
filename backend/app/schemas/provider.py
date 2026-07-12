"""Pydantic schemas for Phase 7 provider + enrichment module.

Splits into multiple small modules for clarity, but all live under
`backend/app/schemas/` so the import path is consistent with the rest
of the codebase.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------
SUPPORTED_PROVIDERS: tuple[str, ...] = (
    "api_football",
    "sportmonks",
    "football_data_org",
    "statsbomb",
    "manual_csv",
)

PAID_PROVIDERS: tuple[str, ...] = ("api_football", "sportmonks")


class ProviderInfo(BaseModel):
    provider: str
    configured: bool
    enabled: bool
    is_paid: bool
    capabilities: list[str] = Field(default_factory=list)
    mode: str = ""
    rate_limit: dict[str, Any] = Field(default_factory=dict)
    note: str = ""


class ProvidersResponse(BaseModel):
    providers: list[ProviderInfo]
    free_mode_only: bool
    disclaimer: str = (
        "本系统不会伪造伤停、阵容、xG 或实时赔率。"
        "所有第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。"
    )


class ProviderHealthEntry(BaseModel):
    provider: str
    configured: bool
    enabled: bool
    health: str  # "ok" / "degraded" / "unconfigured" / "disabled" / "error"
    last_success: Optional[str] = None
    last_error: Optional[str] = None
    used_today: int = 0
    daily_limit: int = 0
    cache_hit_rate: float = 0.0


class ProviderHealthResponse(BaseModel):
    providers: list[ProviderHealthEntry]
    free_mode_only: bool
    disclaimer: str = "健康检查结果基于最近一次同步结果与缓存命中率。"


class ProviderTestRequest(BaseModel):
    provider: str
    competition: Optional[str] = "Premier League"
    season: Optional[str] = None


class ProviderTestResponse(BaseModel):
    provider: str
    configured: bool
    enabled: bool
    success: bool
    message: str
    sample: Optional[dict[str, Any]] = None
    elapsed_ms: Optional[float] = None


# ---------------------------------------------------------------------------
# Enrichment
# ---------------------------------------------------------------------------
class InjuryItem(BaseModel):
    provider: str
    provider_injury_id: Optional[str] = None
    provider_match_id: Optional[str] = None
    competition: Optional[str] = None
    season: Optional[str] = None
    match_date: Optional[str] = None
    team: str
    player_name: str
    player_id: Optional[str] = None
    injury_type: Optional[str] = None
    injury_reason: Optional[str] = None
    status: str = "unknown"  # out / doubtful / questionable / suspended / returned / unknown
    expected_return_date: Optional[str] = None
    severity: str = "unknown"  # low / medium / high / unknown
    is_key_player: bool = False
    source: str = ""
    data_quality: str = "ok"
    fetched_at: Optional[str] = None


class LineupPlayer(BaseModel):
    provider: str
    provider_match_id: Optional[str] = None
    competition: Optional[str] = None
    season: Optional[str] = None
    match_date: Optional[str] = None
    team: str
    player_name: str
    player_id: Optional[str] = None
    position: Optional[str] = None
    shirt_number: Optional[int] = None
    is_starting: bool = True
    is_substitute: bool = False
    formation: Optional[str] = None
    minutes_played: Optional[int] = None
    source: str = ""
    data_quality: str = "ok"
    fetched_at: Optional[str] = None


class LineupBlock(BaseModel):
    formation: Optional[str] = None
    starting: list[LineupPlayer] = Field(default_factory=list)
    substitutes: list[LineupPlayer] = Field(default_factory=list)
    availability: str = "unavailable"  # complete / partial / unavailable
    provider: str = ""


class LiveOddsEntry(BaseModel):
    provider: str
    provider_match_id: Optional[str] = None
    competition: Optional[str] = None
    season: Optional[str] = None
    match_date: Optional[str] = None
    bookmaker: str
    market_type: str = "1x2"
    home_odds: Optional[float] = None
    draw_odds: Optional[float] = None
    away_odds: Optional[float] = None
    overround: Optional[float] = None
    odds_timestamp: Optional[str] = None
    source: str = ""
    data_quality: str = "ok"
    fetched_at: Optional[str] = None


class XGEntry(BaseModel):
    provider: str
    provider_match_id: Optional[str] = None
    competition: Optional[str] = None
    season: Optional[str] = None
    match_date: Optional[str] = None
    home_team: str
    away_team: str
    home_xg: Optional[float] = None
    away_xg: Optional[float] = None
    home_np_xg: Optional[float] = None
    away_np_xg: Optional[float] = None
    source: str = ""
    data_quality: str = "ok"
    fetched_at: Optional[str] = None


class DataQualityBadge(BaseModel):
    has_injuries: bool = False
    has_lineups: bool = False
    has_live_odds: bool = False
    has_xg: bool = False
    providers_used: list[str] = Field(default_factory=list)
    missing_groups: list[str] = Field(default_factory=list)
    last_updated: Optional[str] = None
    freshness: str = "unknown"  # fresh / stale / unknown
    note: str = ""


class MatchEnrichment(BaseModel):
    competition: str
    home_team: str
    away_team: str
    match_date: Optional[str] = None
    fixture: dict[str, Any] = Field(default_factory=dict)
    injuries: dict[str, list[InjuryItem]] = Field(
        default_factory=lambda: {"home_team": [], "away_team": []},
    )
    lineups: dict[str, LineupBlock] = Field(default_factory=dict)
    live_odds: dict[str, Any] = Field(default_factory=dict)
    xg: dict[str, Any] = Field(default_factory=dict)
    data_quality: DataQualityBadge = Field(default_factory=DataQualityBadge)
    disclaimer: str = (
        "本结果仅为数据分析参考，不构成投注建议。"
        "第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。"
    )


class EnrichmentSyncRequest(BaseModel):
    provider: str
    competition: Optional[str] = None
    season: Optional[str] = None
    date: Optional[str] = None
    sync_types: list[str] = Field(
        default_factory=lambda: ["fixtures"],
        description="fixtures / injuries / lineups / odds / xg",
    )


class EnrichmentSyncResponse(BaseModel):
    provider: str
    synced: dict[str, int] = Field(default_factory=dict)
    failed: list[str] = Field(default_factory=list)
    cached: bool = False
    note: str = ""
    disclaimer: str = (
        "本结果仅为数据分析参考，不构成投注建议。"
    )


class InjuriesResponse(BaseModel):
    items: list[InjuryItem]
    total: int
    provider: str
    cached: bool = False


class LineupsResponse(BaseModel):
    home_team: LineupBlock
    away_team: LineupBlock
    provider: str
    cached: bool = False
    note: str = ""


class LiveOddsResponse(BaseModel):
    items: list[LiveOddsEntry]
    total: int
    freshness: str = "unknown"
    provider: str
    cached: bool = False


class XGResponse(BaseModel):
    home_xg: Optional[float] = None
    away_xg: Optional[float] = None
    home_np_xg: Optional[float] = None
    away_np_xg: Optional[float] = None
    coverage: float = 0.0
    sample_size: int = 0
    provider: str = ""
    cached: bool = False


class EnrichmentReportResponse(BaseModel):
    report_markdown: str
    disclaimer: str
    generated_at: Optional[str] = None
