"""Team listing endpoint."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..services import match_service

router = APIRouter(tags=["teams"])


@router.get("/teams", summary="列出球队（可按赛事/赛季/搜索过滤）")
def list_teams(
    competition: Optional[str] = Query(default=None, description="赛事名，如 'Premier League'"),
    season: Optional[str] = Query(default=None, description="赛季名，如 '2023-2024'"),
    search: Optional[str] = Query(default=None, description="队名模糊搜索（不区分大小写）"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return match_service.list_teams(
        db,
        competition=competition,
        season=season,
        search=search,
        limit=limit,
    )
