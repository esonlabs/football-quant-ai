"""第八阶段：报告导出 schemas。"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


REPORT_TYPE_PREDICTION = "prediction"
REPORT_TYPE_ODDS = "odds_analysis"
REPORT_TYPE_BACKTEST = "backtest"
REPORT_TYPE_COVERAGE = "coverage"
REPORT_TYPE_ENRICHMENT = "enrichment"

REPORT_FORMAT_PDF = "pdf"
REPORT_FORMAT_MARKDOWN = "markdown"
REPORT_FORMAT_PNG = "png"
REPORT_FORMAT_HTML = "html"


class ReportExportRequest(BaseModel):
    report_type: str
    source_id: str
    format: str = "pdf"  # pdf | markdown
    title: Optional[str] = None
    is_public: bool = False


class ReportExportResponse(BaseModel):
    report_id: str
    format: str
    download_url: str
    file_size: int = 0
    created_at: str
    title: Optional[str] = None
    is_public: bool = False
    public_share_url: Optional[str] = None
    note: Optional[str] = None


class ReportShareRequest(BaseModel):
    is_public: bool = True


class ReportShareResponse(BaseModel):
    report_id: str
    is_public: bool
    public_share_token: Optional[str] = None
    public_share_url: Optional[str] = None


class ReportPublicView(BaseModel):
    report_id: str
    report_type: str
    title: Optional[str] = None
    format: str
    created_at: Optional[str] = None
    body_markdown: str
    body_html: Optional[str] = None
    download_url: Optional[str] = None
    disclaimer: str
