"""Competition listing endpoint."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..services import match_service

router = APIRouter(tags=["competitions"])


@router.get("/competitions", summary="列出所有赛事")
def list_competitions(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return match_service.list_competitions(db)
