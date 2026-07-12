"""Match listing endpoint."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..schemas.match import MatchListResponse
from ..services import match_service

router = APIRouter(tags=["matches"])


@router.get(
    "/matches",
    response_model=MatchListResponse,
    summary="分页列出比赛",
)
def list_matches(
    competition: Optional[str] = Query(default=None, description="赛事名"),
    season: Optional[str] = Query(default=None, description="赛季名，如 '2023-2024' 或 '2018'"),
    team: Optional[str] = Query(default=None, description="队名（主队或客队）"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> MatchListResponse:
    return match_service.list_matches(
        db,
        competition=competition,
        season=season,
        team=team,
        limit=limit,
        offset=offset,
    )
