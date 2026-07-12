"""Pydantic schemas for matches."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class MatchItem(BaseModel):
    """One match row returned by the /api/matches endpoint."""
    id: Optional[int] = None
    competition: Optional[str] = None
    season: Optional[str] = None
    tournament_year: Optional[int] = None
    match_date: Optional[str] = None  # ISO 8601 string
    round: Optional[str] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    full_time_result: Optional[str] = None
    half_time_home_score: Optional[int] = None
    half_time_away_score: Optional[int] = None
    home_shots: Optional[int] = None
    away_shots: Optional[int] = None
    home_corners: Optional[int] = None
    away_corners: Optional[int] = None
    home_odds: Optional[float] = None
    draw_odds: Optional[float] = None
    away_odds: Optional[float] = None
    stadium: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    source: Optional[str] = None
    data_quality: Optional[str] = None


class MatchListResponse(BaseModel):
    items: list[MatchItem]
    total: int
    limit: int
    offset: int
