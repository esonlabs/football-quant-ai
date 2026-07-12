"""Coverage endpoint.

Returns the auto-generated `data_coverage_report.md` plus a
structured summary flag (has_worldcup_data, has_odds, etc.).
"""
from __future__ import annotations

from fastapi import APIRouter

from ..schemas.coverage import CoverageResponse
from ..services import coverage_service

router = APIRouter(tags=["coverage"])


@router.get(
    "/coverage",
    response_model=CoverageResponse,
    summary="读取数据覆盖率报告",
)
def get_coverage() -> CoverageResponse:
    return coverage_service.get_coverage()
