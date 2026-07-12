"""Pydantic schemas for SEO public endpoints (Phase 9)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class SeoLeague(BaseModel):
    slug: str
    name: str
    country: Optional[str] = None
    match_count: int = 0
    team_count: int = 0
    season_count: int = 0
    goal_count: int = 0
    home_win_pct: Optional[float] = None
    draw_pct: Optional[float] = None
    away_win_pct: Optional[float] = None
    seasons: list[str] = Field(default_factory=list)
    updated_at: Optional[str] = None


class SeoLeagueList(BaseModel):
    items: list[SeoLeague]
    total: int


class SeoTeam(BaseModel):
    slug: str
    name: str
    competition: Optional[str] = None
    competition_slug: Optional[str] = None
    match_count: int = 0
    updated_at: Optional[str] = None


class SeoTeamList(BaseModel):
    items: list[SeoTeam]
    total: int


class SeoTeamStats(BaseModel):
    matches: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    home_matches: int = 0
    home_wins: int = 0
    home_goals_for: int = 0
    home_goals_against: int = 0
    away_matches: int = 0
    away_wins: int = 0
    away_goals_for: int = 0
    away_goals_against: int = 0
    elo: Optional[float] = None
    form_last5: Optional[str] = None
    form_last10: Optional[str] = None


class SeoRecentMatch(BaseModel):
    id: Optional[int] = None
    date: str
    competition: Optional[str] = None
    home: str
    away: str
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None


class SeoTeamCommonOpponent(BaseModel):
    name: str
    slug: str
    matches: int


class SeoTeamDetail(BaseModel):
    team: SeoTeam
    stats: Optional[SeoTeamStats] = None
    recent_matches: list[SeoRecentMatch] = Field(default_factory=list)
    common_opponents: list[SeoTeamCommonOpponent] = Field(default_factory=list)


class SeoH2HMatch(BaseModel):
    date: str
    competition: Optional[str] = None
    home: str
    away: str
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None


class SeoCompareTeam(BaseModel):
    slug: str
    name: str
    matches: int = 0


class SeoCompareSummary(BaseModel):
    home_wins: int = 0
    draws: int = 0
    away_wins: int = 0
    total: int = 0


class SeoCompareResult(BaseModel):
    home: SeoCompareTeam
    away: SeoCompareTeam
    head_to_head: list[SeoH2HMatch] = Field(default_factory=list)
    summary: SeoCompareSummary
    available: bool


class SeoMatch(BaseModel):
    id: Optional[int] = None
    date: str
    competition: Optional[str] = None
    home: str
    home_slug: str
    away: str
    away_slug: str
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    status: Optional[str] = None


class SeoMatchPreview(BaseModel):
    match: SeoMatch
    head_to_head: list[SeoH2HMatch] = Field(default_factory=list)
    home_recent: list[SeoH2HMatch] = Field(default_factory=list)
    away_recent: list[SeoH2HMatch] = Field(default_factory=list)
    data_quality: str = "unknown"


class SeoMatchList(BaseModel):
    items: list[SeoMatch]
    total: int


class SeoWorldcup(BaseModel):
    year: int
    match_count: int = 0
    goal_count: int = 0
    has_knockout: bool = False
    champion: Optional[str] = None
    has_results: bool = False
    host: Optional[str] = None
    note: Optional[str] = None


class SeoWorldcupList(BaseModel):
    items: list[SeoWorldcup]
    total: int


class SeoGlossaryEntry(BaseModel):
    slug: str
    title: str
    category: str
    summary: str


class SeoGlossaryList(BaseModel):
    items: list[SeoGlossaryEntry]
    total: int


class SeoGuideEntry(BaseModel):
    slug: str
    title: str
    description: str
    category: str
    updated: str


class SeoGuideList(BaseModel):
    items: list[SeoGuideEntry]
    total: int
