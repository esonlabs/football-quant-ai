"""SEO public endpoints (Phase 9).

All endpoints are read-only, require no authentication and return
aggregated, non-personal data sourced from the existing SQLite
database. When data is missing, the response stays empty rather than
fabricating values.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..db.database import get_db
from ..schemas.seo import (
    SeoCompareResult,
    SeoGlossaryList,
    SeoGuideList,
    SeoLeagueList,
    SeoMatchList,
    SeoMatchPreview,
    SeoTeamDetail,
    SeoTeamList,
    SeoWorldcupList,
)
from ..services import seo_service

log = logging.getLogger(__name__)

router = APIRouter(prefix="/seo", tags=["seo"])


@router.get(
    "/leagues",
    response_model=SeoLeagueList,
    summary="公开联赛摘要列表 (Phase 9 SEO)",
)
def get_seo_leagues(db: Session = Depends(get_db)) -> SeoLeagueList:
    return seo_service.list_leagues(db)


@router.get(
    "/teams",
    response_model=SeoTeamList,
    summary="公开球队摘要列表 (Phase 9 SEO)",
)
def get_seo_teams(
    competition: Optional[str] = Query(default=None, description="赛事名"),
    search: Optional[str] = Query(default=None, description="队名模糊搜索"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> SeoTeamList:
    return seo_service.list_teams(
        db, competition=competition, search=search, limit=limit
    )


@router.get(
    "/team/{team_slug}",
    response_model=Optional[SeoTeamDetail],
    summary="公开球队详情 (Phase 9 SEO)",
)
def get_seo_team(
    team_slug: str,
    db: Session = Depends(get_db),
) -> Optional[SeoTeamDetail]:
    detail = seo_service.get_team_detail(db, team_slug)
    if not detail:
        raise HTTPException(status_code=404, detail="team not found")
    return detail


@router.get(
    "/compare",
    response_model=Optional[SeoCompareResult],
    summary="公开两队历史交锋 (Phase 9 SEO)",
)
def get_seo_compare(
    home: str = Query(..., description="主队 slug"),
    away: str = Query(..., description="客队 slug"),
    db: Session = Depends(get_db),
) -> Optional[SeoCompareResult]:
    res = seo_service.compare_teams(db, home, away)
    if not res:
        raise HTTPException(status_code=404, detail="teams not found")
    return res


@router.get(
    "/match-preview",
    response_model=Optional[SeoMatchPreview],
    summary="公开比赛预览 (Phase 9 SEO)",
)
def get_seo_match_preview(
    match: str = Query(..., description="比赛 slug, 例如 home-vs-away-YYYY-MM-DD"),
    db: Session = Depends(get_db),
) -> Optional[SeoMatchPreview]:
    res = seo_service.match_preview(db, match)
    if not res:
        raise HTTPException(status_code=404, detail="match not found")
    return res


@router.get(
    "/match-preview/list",
    response_model=SeoMatchList,
    summary="公开近期比赛列表 (Phase 9 SEO)",
)
def get_seo_match_list(
    competition: Optional[str] = Query(default=None, description="赛事名"),
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> SeoMatchList:
    return seo_service.list_recent_matches(
        db, competition=competition, limit=limit
    )


@router.get(
    "/worldcup",
    response_model=SeoWorldcupList,
    summary="公开世界杯年份汇总 (Phase 9 SEO)",
)
def get_seo_worldcup(db: Session = Depends(get_db)) -> SeoWorldcupList:
    return seo_service.list_worldcup(db)


@router.get(
    "/glossary",
    response_model=SeoGlossaryList,
    summary="公开术语目录 (Phase 9 SEO)",
)
def get_seo_glossary() -> SeoGlossaryList:
    return seo_service.list_glossary()


@router.get(
    "/guides",
    response_model=SeoGuideList,
    summary="公开指南目录 (Phase 9 SEO)",
)
def get_seo_guides() -> SeoGuideList:
    return seo_service.list_guides()
