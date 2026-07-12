"""Pydantic schemas for coverage information."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class CoverageSummary(BaseModel):
    has_worldcup_data: bool
    has_league_data: bool
    has_odds: bool
    has_xg: bool
    has_injuries: bool
    has_lineups: bool


class CoverageResponse(BaseModel):
    report_markdown: str
    summary: CoverageSummary
