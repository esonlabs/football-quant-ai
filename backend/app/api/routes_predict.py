"""Predict endpoint (login optional; usage guard applies only when authenticated)."""
from __future__ import annotations

import logging
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth.dependencies import UserContext, get_optional_user
from ..auth.usage_guard import (
    USAGE_TYPE_PREDICTION,
    check_and_consume,
)
from ..db.database import get_db
from ..schemas.prediction import PredictRequest, PredictResponse
from ..services import prediction_service
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(tags=["predict"])


def _new_history_id() -> str:
    return f"pred_{secrets.token_hex(8)}"


@router.post(
    "/predict",
    response_model=PredictResponse,
    summary="胜平负预测",
    description=(
        "基于历史真实比赛数据，使用 Elo + Poisson + Dixon-Coles 集成模型进行胜平负预测。\n\n"
        "**注意**：本结果仅为数据分析参考，不构成投注建议。"
        "\n\n登录用户会按套餐统计每日使用次数；未登录也可直接调用。"
    ),
)
def predict(
    req: PredictRequest,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_optional_user),
) -> PredictResponse:
    import os

    # 免责声明仅对已登录用户校验
    if ctx.is_authenticated() and os.environ.get("REQUIRE_DISCLAIMER_ACK", "true").lower() == "true":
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

    # 次数检查 + 记录 usage（仅登录用户）
    if ctx.is_authenticated():
        check_and_consume(
            user=ctx,
            usage_type=USAGE_TYPE_PREDICTION,
            resource_id=f"{req.competition}|{req.home_team}|{req.away_team}",
            endpoint="/api/predict",
        )

    try:
        # Phase 10 修正:prediction_service 已实现,直接走 service
        # service 内部调 state.predict_match(带 cache / 温度校准)+ 拼 v1 完整字段
        result = prediction_service.predict(db, req)
    except prediction_service.PredictError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc.message))
    except Exception as exc:  # noqa: BLE001
        log.exception("Unhandled error in /api/predict: %s", exc)
        raise HTTPException(status_code=500, detail="服务器内部错误")

    # 写入 prediction_history（仅登录用户）
    if not ctx.is_authenticated():
        return result

    try:
        user_storage.insert_prediction_history(
            history_id=_new_history_id(),
            user_id=ctx.user_id,
            payload={
                "competition": result.competition,
                "home_team": result.home_team,
                "away_team": result.away_team,
                "match_date": result.match_date,
                "home_win_probability": result.home_win_probability,
                "draw_probability": result.draw_probability,
                "away_win_probability": result.away_win_probability,
                "confidence": result.confidence,
                "state_version": (
                    result.enrichment_summary.state_version
                    if result.enrichment_summary else ""
                ),
                "feature_summary": (
                    result.feature_summary.model_dump() if result.feature_summary else None
                ),
                "enrichment_summary": (
                    result.enrichment_summary.model_dump() if result.enrichment_summary else None
                ),
                "explanation": result.explanation,
            },
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("insert_prediction_history failed: %s", exc)

    return result
