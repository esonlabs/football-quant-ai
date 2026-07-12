"""第八阶段：报告导出 API。"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from ..auth.dependencies import UserContext, get_current_user, get_optional_user
from ..reports import report_builder, report_storage
from ..schemas.reports import (
    ReportExportRequest,
    ReportExportResponse,
    ReportPublicView,
    ReportShareRequest,
    ReportShareResponse,
)
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(prefix="/reports", tags=["reports"])


def _is_pdf_allowed(role: str) -> bool:
    return role in {"pro", "admin"}


@router.post("/export", response_model=ReportExportResponse, summary="导出报告")
def export_report(
    req: ReportExportRequest,
    request: Request,
    ctx: UserContext = Depends(get_current_user),
) -> ReportExportResponse:
    if req.format.lower() == "pdf" and not _is_pdf_allowed(ctx.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "PDF 导出仅对 Pro 用户开放。", "code": "pro_required"},
        )

    try:
        report = report_builder.build_report(
            report_type=req.report_type, source_id=req.source_id, format=req.format
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("build_report failed: %s", exc)
        raise HTTPException(status_code=500, detail="生成报告失败")

    saved = report_storage.save_report(
        user_id=ctx.user_id,
        report_type=req.report_type,
        source_id=req.source_id,
        title=req.title or report["title"],
        format=req.format,
        markdown=report["markdown"],
        is_public=req.is_public,
    )

    # 记录 usage（report_export）
    try:
        from ..auth.usage_guard import USAGE_TYPE_REPORT_EXPORT
        from ..db.database import get_session_local
        from sqlalchemy import text
        factory = get_session_local()
        if factory is not None:
            s = factory()
            try:
                s.execute(
                    text("""
                    INSERT INTO usage_logs
                      (user_id, usage_type, endpoint, resource_id, date, count, metadata_json, created_at)
                    VALUES
                      (:uid, :ut, :ep, :rid, :d, 1, :meta, :now)
                    """),
                    {
                        "uid": ctx.user_id,
                        "ut": USAGE_TYPE_REPORT_EXPORT,
                        "ep": "/api/reports/export",
                        "rid": saved["report_id"],
                        "d": datetime.utcnow().strftime("%Y-%m-%d"),
                        "meta": f"format={req.format}",
                        "now": datetime.utcnow().isoformat(timespec="seconds"),
                    },
                )
                s.commit()
            finally:
                s.close()
    except Exception as exc:  # noqa: BLE001
        log.warning("report_export usage log failed: %s", exc)

    base = str(request.base_url).rstrip("/")
    return ReportExportResponse(
        report_id=saved["report_id"],
        format=saved["format"],
        download_url=f"{base}/api/reports/{saved['report_id']}/download",
        file_size=saved.get("size") or 0,
        created_at=datetime.utcnow().isoformat(timespec="seconds"),
        title=req.title or report["title"],
        is_public=req.is_public,
        public_share_url=(
            f"{base}/api/reports/public/{saved['public_share_token']}"
            if req.is_public and saved.get("public_share_token")
            else None
        ),
    )


@router.get("/{report_id}", summary="获取报告元信息")
def get_report(report_id: str, ctx: UserContext = Depends(get_current_user)) -> dict:
    row = user_storage.fetch_exported_report(report_id)
    if not row:
        raise HTTPException(status_code=404, detail="未找到报告")
    if row["user_id"] != ctx.user_id and ctx.role != "admin":
        raise HTTPException(status_code=403, detail="无权查看该报告")
    return row


@router.get("/{report_id}/download", summary="下载报告文件")
def download_report(
    report_id: str,
    ctx: UserContext = Depends(get_current_user),
) -> FileResponse:
    row = user_storage.fetch_exported_report(report_id)
    if not row:
        raise HTTPException(status_code=404, detail="未找到报告")
    if row["user_id"] != ctx.user_id and ctx.role != "admin":
        raise HTTPException(status_code=403, detail="无权下载该报告")
    p = Path(row["file_path"])
    if not p.exists():
        raise HTTPException(status_code=410, detail="文件已不存在")
    media_type = "application/pdf" if row["format"] == "pdf" else "text/markdown"
    if row["format"] == "html":
        media_type = "text/html"
    return FileResponse(
        path=str(p),
        media_type=media_type,
        filename=p.name,
    )


@router.post("/{report_id}/share", response_model=ReportShareResponse, summary="公开 / 取消分享")
def share_report(
    report_id: str,
    req: ReportShareRequest,
    ctx: UserContext = Depends(get_current_user),
) -> ReportShareResponse:
    row = user_storage.fetch_exported_report(report_id)
    if not row:
        raise HTTPException(status_code=404, detail="未找到报告")
    if row["user_id"] != ctx.user_id and ctx.role != "admin":
        raise HTTPException(status_code=403, detail="无权操作该报告")
    import secrets
    token = None
    if req.is_public:
        token = row.get("public_share_token") or secrets.token_urlsafe(16)
    user_storage.update_report_share(report_id, is_public=req.is_public, token=token)
    return ReportShareResponse(
        report_id=report_id,
        is_public=req.is_public,
        public_share_token=token,
        public_share_url=f"/reports/public/{token}" if token else None,
    )


@router.delete("/{report_id}", summary="删除报告")
def delete_report(report_id: str, ctx: UserContext = Depends(get_current_user)) -> dict:
    row = user_storage.fetch_exported_report(report_id)
    if not row:
        raise HTTPException(status_code=404, detail="未找到报告")
    if row["user_id"] != ctx.user_id and ctx.role != "admin":
        raise HTTPException(status_code=403, detail="无权删除该报告")
    user_storage.delete_exported_report(report_id, user_id=ctx.user_id if ctx.role != "admin" else None)
    return {"ok": True}


@router.get("/public/{token}", response_model=ReportPublicView, summary="公开分享的报告（无需登录）")
def public_report(token: str) -> ReportPublicView:
    row = user_storage.fetch_exported_report_by_token(token)
    if not row or not row.get("is_public"):
        raise HTTPException(status_code=404, detail="未找到公开报告")
    p = Path(row["file_path"])
    body = ""
    if p.exists():
        try:
            body = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            body = ""
    return ReportPublicView(
        report_id=row["report_id"],
        report_type=row["report_type"],
        title=row.get("title"),
        format=row["format"],
        created_at=row.get("created_at"),
        body_markdown=body,
        body_html=None,
        download_url=f"/api/reports/{row['report_id']}/download",
        disclaimer="本系统所有结果仅为数据分析参考，不构成投注建议。",
    )
