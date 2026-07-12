"""Backtest API routes (Phase 5 + Phase 8: 鉴权 + 使用次数)。

Endpoints (all under /api/backtest):

- GET  /backtest/runs                      — list recent runs
- POST /backtest/run                       — start a new run (sync, Pro+)
- GET  /backtest/{run_id}                  — run metadata
- GET  /backtest/{run_id}/metrics          — per-model metrics
- GET  /backtest/{run_id}/predictions      — per-match predictions
- GET  /backtest/{run_id}/report           — Markdown report
- GET  /backtest/{run_id}/calibration      — calibration outputs
- GET  /backtest/{run_id}/comparison       — cross-model comparison
- GET  /backtest/health                    — liveness + disclaimer

第八阶段：POST /backtest/run 仅 Pro / admin 可调用，且按套餐限制
每日次数；其他只读端点保持登录可访问。
"""
from __future__ import annotations

import logging
import os
import secrets
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth.dependencies import UserContext, get_current_user, require_pro_user
from ..auth.usage_guard import (
    USAGE_TYPE_BACKTEST,
    check_and_consume,
)
from ..db.database import get_db
from ..db import repositories as repo
from ..schemas.backtest import (
    BacktestCalibrationResponse,
    BacktestComparisonResponse,
    BacktestHealthResponse,
    BacktestMetricsResponse,
    BacktestPredictionsResponse,
    BacktestReportResponse,
    BacktestRunInfo,
    BacktestRunRequest,
    BacktestRunResponse,
    BacktestRunsListResponse,
)
from ..services import backtest_service
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(tags=["backtest"])


DISCLAIMER = (
    "历史回测结果不代表未来比赛一定准确。"
    "本结果仅为数据分析参考，不构成投注建议。"
)


def _new_backtest_id() -> str:
    return f"bt_{secrets.token_hex(8)}"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _require_db(db: Optional[Session]) -> None:
    if db is None:
        raise HTTPException(status_code=503, detail="后端数据库不可用，请先生成 SQLite。")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@router.get("/backtest/health", response_model=BacktestHealthResponse, summary="回测服务健康检查")
def health() -> BacktestHealthResponse:
    return BacktestHealthResponse(
        status="ok",
        service="football-quant-ai-backtest",
        note="回测接口仅基于历史已结束比赛，每场预测只使用赛前数据。",
        extra={"disclaimer": DISCLAIMER},
    )


# ---------------------------------------------------------------------------
# List runs
# ---------------------------------------------------------------------------
@router.get("/backtest/runs", response_model=BacktestRunsListResponse, summary="列出最近回测运行")
def list_runs(
    limit: int = Query(50, ge=1, le=200),
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestRunsListResponse:
    _require_db(db)
    try:
        rows = backtest_service.list_runs(db, limit=limit)
    except Exception as exc:  # noqa: BLE001
        log.exception("Failed to list backtest runs: %s", exc)
        raise HTTPException(status_code=500, detail="列出回测运行失败")
    items = []
    for r in rows:
        items.append(BacktestRunInfo(
            run_id=r["run_id"],
            competition=r["competition"],
            season_start=r["season_start"],
            season_end=r["season_end"],
            models=r.get("models") or [],
            min_training_matches=int(r.get("min_training_matches") or 0),
            calibration_method=r.get("calibration_method") or "none",
            started_at=r.get("started_at"),
            finished_at=r.get("finished_at"),
            status=r.get("status") or "unknown",
            total_candidate_matches=int(r.get("total_candidate_matches") or 0),
            tested_matches=int(r.get("tested_matches") or 0),
            skipped_matches=int(r.get("skipped_matches") or 0),
            best_model_by_log_loss=r.get("best_model_by_log_loss"),
            report_path=r.get("report_path"),
            notes=r.get("notes"),
        ))
    return BacktestRunsListResponse(items=items, total=len(items))


# ---------------------------------------------------------------------------
# Start a new run
# ---------------------------------------------------------------------------
@router.post(
    "/backtest/run",
    response_model=BacktestRunResponse,
    summary="运行一次回测（同步，仅 Pro / admin）",
    description=(
        "对历史已结束比赛做时间序列回测。每场预测只能使用该比赛日期之前的数据，"
        "不存在未来数据泄漏。回测完成后会生成 Markdown 报告并写入 SQLite。"
        "\n\n**第八阶段**：本接口仅 Pro / admin 可调用，并按套餐统计每日次数。"
    ),
)
def run_backtest(
    req: BacktestRunRequest,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(require_pro_user),
) -> BacktestRunResponse:
    _require_db(db)

    if os.environ.get("REQUIRE_DISCLAIMER_ACK", "true").lower() == "true":
        ack = user_storage.fetch_disclaimer_ack(
            ctx.user_id, os.environ.get("DISCLAIMER_VERSION", "v1.0")
        )
        if not ack:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "请先确认风险免责声明。",
                    "code": "disclaimer_required",
                    "requires_disclaimer_ack": True,
                },
            )

    check_and_consume(
        user=ctx,
        usage_type=USAGE_TYPE_BACKTEST,
        resource_id=f"{req.competition}|{req.season_start}|{req.season_end}",
        endpoint="/api/backtest/run",
    )

    try:
        result = backtest_service.run_backtest(db, req)
    except backtest_service.BacktestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("Unhandled error in /api/backtest/run: %s", exc)
        raise HTTPException(status_code=500, detail="回测执行失败")

    # 写 backtest_history
    try:
        metrics_rows = backtest_service.get_metrics(db, result.run_id) or []
        metrics_summary = {
            m.get("model_name"): {
                "accuracy": m.get("accuracy"),
                "log_loss": m.get("log_loss"),
                "brier_score": m.get("brier_score"),
                "expected_calibration_error": m.get("expected_calibration_error"),
            }
            for m in metrics_rows
            if m.get("model_name")
        }
        user_storage.insert_backtest_history(
            backtest_id=_new_backtest_id(),
            user_id=ctx.user_id,
            run_id=result.run_id,
            competition=req.competition,
            season_start=req.season_start,
            season_end=req.season_end,
            models=list(req.models or []),
            metrics_summary=metrics_summary,
            report_path=result.report_path,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("insert_backtest_history failed: %s", exc)

    return result


# ---------------------------------------------------------------------------
# Run detail
# ---------------------------------------------------------------------------
@router.get("/backtest/{run_id}", response_model=BacktestRunInfo, summary="获取单次回测元信息")
def get_run(
    run_id: str,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestRunInfo:
    _require_db(db)
    r = backtest_service.get_run(db, run_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    return BacktestRunInfo(
        run_id=r["run_id"],
        competition=r["competition"],
        season_start=r["season_start"],
        season_end=r["season_end"],
        models=r.get("models") or [],
        min_training_matches=int(r.get("min_training_matches") or 0),
        calibration_method=r.get("calibration_method") or "none",
        started_at=r.get("started_at"),
        finished_at=r.get("finished_at"),
        status=r.get("status") or "unknown",
        total_candidate_matches=int(r.get("total_candidate_matches") or 0),
        tested_matches=int(r.get("tested_matches") or 0),
        skipped_matches=int(r.get("skipped_matches") or 0),
        best_model_by_log_loss=r.get("best_model_by_log_loss"),
        report_path=r.get("report_path"),
        notes=r.get("notes"),
    )


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
@router.get(
    "/backtest/{run_id}/metrics",
    response_model=BacktestMetricsResponse,
    summary="获取每个模型的评估指标",
)
def get_metrics(
    run_id: str,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestMetricsResponse:
    _require_db(db)
    rows = backtest_service.get_metrics(db, run_id)
    if not rows:
        if not backtest_service.get_run(db, run_id):
            raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    from ..schemas.backtest import BacktestMetric
    metrics = [BacktestMetric(**r) for r in rows]
    return BacktestMetricsResponse(run_id=run_id, metrics=metrics)


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------
@router.get(
    "/backtest/{run_id}/predictions",
    response_model=BacktestPredictionsResponse,
    summary="获取回测每场预测明细",
)
def get_predictions(
    run_id: str,
    model_name: Optional[str] = Query(None, description="按模型过滤"),
    competition: Optional[str] = Query(None, description="按联赛过滤（未实现，传值将被忽略）"),
    season: Optional[str] = Query(None, description="按赛季过滤"),
    team: Optional[str] = Query(None, description="按主队或客队过滤"),
    only_wrong: bool = Query(False, description="只返回未命中的预测"),
    limit: int = Query(200, ge=1, le=2000),
    offset: int = Query(0, ge=0, le=1_000_000),
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestPredictionsResponse:
    _require_db(db)
    if not backtest_service.get_run(db, run_id):
        raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    page = backtest_service.get_predictions(
        db,
        run_id,
        model_name=model_name,
        season=season,
        team=team,
        only_wrong=only_wrong,
        limit=limit,
        offset=offset,
    )
    from ..schemas.backtest import BacktestPrediction
    items = [BacktestPrediction(**it) for it in page["items"]]
    return BacktestPredictionsResponse(
        run_id=run_id,
        items=items,
        total=int(page.get("total") or 0),
        limit=int(page.get("limit") or limit),
        offset=int(page.get("offset") or offset),
    )


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
@router.get(
    "/backtest/{run_id}/report",
    response_model=BacktestReportResponse,
    summary="获取回测 Markdown 报告",
)
def get_report(
    run_id: str,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestReportResponse:
    _require_db(db)
    if not backtest_service.get_run(db, run_id):
        raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    md = backtest_service.get_report(db, run_id)
    if md is None:
        raise HTTPException(status_code=500, detail="无法生成回测报告")
    return BacktestReportResponse(run_id=run_id, report_markdown=md, disclaimer=DISCLAIMER)


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
@router.get(
    "/backtest/{run_id}/calibration",
    response_model=BacktestCalibrationResponse,
    summary="获取概率校准结果",
)
def get_calibration(
    run_id: str,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestCalibrationResponse:
    _require_db(db)
    if not backtest_service.get_run(db, run_id):
        raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    rows = backtest_service.get_calibrations(db, run_id)
    from ..schemas.backtest import CalibrationResult
    out: list[CalibrationResult] = []
    for r in rows:
        buckets = r.get("buckets") or {}
        from ..schemas.backtest import CalibrationBucket
        before = [
            CalibrationBucket(
                bucket=b.get("bucket", ""),
                lower=float(b.get("lower", 0.0)),
                upper=float(b.get("upper", 0.0)),
                match_count=int(b.get("match_count", 0) or 0),
                average_confidence=b.get("average_confidence"),
                actual_accuracy=b.get("actual_accuracy"),
                calibration_gap=b.get("calibration_gap"),
            )
            for b in (buckets.get("before") or buckets if isinstance(buckets, list) else [])
        ]
        out.append(
            CalibrationResult(
                run_id=run_id,
                model_name=r.get("model_name", ""),
                calibration_method=r.get("calibration_method", "none"),
                enabled=bool(r.get("enabled")),
                note=r.get("note", ""),
                before=r.get("before") or {},
                after=r.get("after") or {},
                buckets_before=before,
                buckets_after=[],
            )
        )
    return BacktestCalibrationResponse(run_id=run_id, calibrations=out)


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
@router.get(
    "/backtest/{run_id}/comparison",
    response_model=BacktestComparisonResponse,
    summary="获取模型对比",
)
def get_comparison(
    run_id: str,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_current_user),
) -> BacktestComparisonResponse:
    _require_db(db)
    if not backtest_service.get_run(db, run_id):
        raise HTTPException(status_code=404, detail=f"未找到 run_id = {run_id}")
    rows = backtest_service.get_comparisons(db, run_id)
    from ..schemas.backtest import ModelComparison
    items = [ModelComparison(**r) for r in rows]
    best_ll = next((c.model_name for c in items if c.best_model_by_log_loss), None)
    best_acc = next((c.model_name for c in items if c.best_model_by_accuracy), None)
    best_brier = next((c.model_name for c in items if c.best_model_by_brier), None)
    note = (
        "本对比基于历史回测样本，不能代表未来比赛一定命中。"
        "建议同时关注 Accuracy、Log Loss 与 Brier Score 综合表现。"
    )
    return BacktestComparisonResponse(
        run_id=run_id,
        comparison=items,
        best_model_by_log_loss=best_ll,
        best_model_by_accuracy=best_acc,
        best_model_by_brier=best_brier,
        note=note,
    )
