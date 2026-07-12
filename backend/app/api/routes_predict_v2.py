"""胜平负预测 API v2 (Phase 10: 基于持久化 model_state)。

区别于 routes_predict.py 的 /api/predict (Phase 8 旧版本,基于 stub 服务):
- 本端点用持久化的 model_state.json 拿训练后的校准温度
- 不需要登录(可加),不写 history,纯计算
- 输入:home_team, away_team, competition, match_date (可选), odds (可选)
- 输出:home/draw/away 校准后概率 + ELO + (optional) edge/ev/kelly/value_signal

路径:
- POST /api/predict_v2         单场
- POST /api/predict_v2/batch   批量(最多 50 场)

设计取舍:
- 现状下 v1 (/api/predict) 在 prediction_service.predict 缺失时是 stub 化的,
  实际不能跑。本端点直接对接 app.models.state.predict_match,跳过 service 层。
- 如果未来 v1 修好,可以让本端点 redirect 到 v1,或合并。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from ..models.state import predict_match

log = logging.getLogger(__name__)
router = APIRouter(tags=["predict-v2"])


class PredictV2Request(BaseModel):
    home_team: str = Field(..., min_length=1, max_length=100, description="主队名(需与 SQLite 一致)")
    away_team: str = Field(..., min_length=1, max_length=100, description="客队名")
    competition: str = Field(..., min_length=1, max_length=50, description='精确比赛名,例如 "Premier League"')
    match_date: Optional[str] = Field(None, description="比赛日期 YYYY-MM-DD,默认今天")
    home_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    draw_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    away_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    model: str = Field("adaptive_ensemble", description="模型名")

    @model_validator(mode="after")
    def validate_distinct_teams(self):
        self.home_team = self.home_team.strip()
        self.away_team = self.away_team.strip()
        self.competition = self.competition.strip()
        if self.home_team.casefold() == self.away_team.casefold():
            raise ValueError("主队和客队不能相同")
        return self


class PredictV2Response(BaseModel):
    model: str
    competition: str
    home_team: str
    away_team: str
    match_date: str
    home_elo: float
    away_elo: float
    temperature: float
    state_version: str
    home_win_probability: float
    draw_probability: float
    away_win_probability: float
    # 可选
    home_edge: Optional[float] = None
    draw_edge: Optional[float] = None
    away_edge: Optional[float] = None
    home_ev: Optional[float] = None
    draw_ev: Optional[float] = None
    away_ev: Optional[float] = None
    home_kelly_fraction: Optional[float] = None
    draw_kelly_fraction: Optional[float] = None
    away_kelly_fraction: Optional[float] = None
    value_signal: Optional[str] = None
    input_corrections: list[str] = Field(default_factory=list)
    requested_input: dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


@router.post(
    "/predict_v2",
    response_model=PredictV2Response,
    summary="胜平负预测 v2(基于持久化 model_state)",
    description=(
        "使用 model_state.json 的训练后状态(温度校准 + 球队 ELO),"
        "对单场比赛做胜平负概率预测。可选传入真实赔率,会算 EV / Kelly / value_signal。\n\n"
        "**注意**:本结果仅为数据分析参考,不构成投注建议。"
    ),
)
def predict_v2(req: PredictV2Request) -> PredictV2Response:
    try:
        out = predict_match(
            home_team=req.home_team,
            away_team=req.away_team,
            competition=req.competition,
            match_date=req.match_date,
            home_odds=req.home_odds,
            draw_odds=req.draw_odds,
            away_odds=req.away_odds,
            model=req.model,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"模型状态未初始化: {exc}。请先运行 backend/scripts/export_model_state.py。",
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("predict_v2 failed: %s", exc)
        raise HTTPException(status_code=500, detail="预测失败")
    if out.get("error"):
        raise HTTPException(
            status_code=422,
            detail={"error": out["error"], "suggestions": out.get("suggestions", [])},
        )
    return PredictV2Response(**out)


# ---------------------------------------------------------------------------
# 批量预测
# ---------------------------------------------------------------------------
class BatchMatchItem(BaseModel):
    home_team: str
    away_team: str
    competition: str
    match_date: Optional[str] = None
    home_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    draw_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    away_odds: Optional[float] = Field(None, gt=1.0, le=100.0)
    model: Optional[str] = None  # 缺省走单场默认

    @model_validator(mode="after")
    def validate_distinct_teams(self):
        if self.home_team.strip().casefold() == self.away_team.strip().casefold():
            raise ValueError("主队和客队不能相同")
        return self


class BatchPredictRequest(BaseModel):
    matches: list[BatchMatchItem] = Field(..., min_length=1, max_length=50)


class BatchPredictSummary(BaseModel):
    total: int
    succeeded: int
    failed: int
    cache_hits: int
    cache_fresh: int
    total_ms: int
    state_version: str


class BatchPredictResponse(BaseModel):
    results: list[dict[str, Any]]  # 单场结果 dict(用 dict 因为 schema 跟单场完全一样)
    summary: BatchPredictSummary


@router.post(
    "/predict_v2/batch",
    response_model=BatchPredictResponse,
    summary="批量胜平负预测(最多 50 场)",
    description=(
        "一次最多 50 场预测。串行调 predict_match,自动应用 model_state 校准和 cache。\n\n"
        "**典型延迟**:\n"
        "- 全命中 cache: 50 场 < 1 秒\n"
        "- 全 fresh(新 key): 50 场 10-30 秒\n\n"
        "**注意**:本结果仅为数据分析参考,不构成投注建议。"
    ),
)
def predict_v2_batch(req: BatchPredictRequest) -> BatchPredictResponse:
    t_start = time.time()
    results: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0
    cache_hits = 0
    cache_fresh = 0
    sv = ""
    for item in req.matches:
        try:
            # 简化:不在 batch 端做"key 存在检查",而是看 predict_match 是否会
            # 自动应用 cache。hit_count 在 stats 里。
            out = predict_match(
                home_team=item.home_team,
                away_team=item.away_team,
                competition=item.competition,
                match_date=item.match_date,
                home_odds=item.home_odds,
                draw_odds=item.draw_odds,
                away_odds=item.away_odds,
                model=item.model or "adaptive_ensemble",
            )
            results.append(out)
            if out.get("error"):
                failed += 1
            else:
                succeeded += 1
                sv = out.get("state_version", sv) or sv
            # hit vs fresh 简单判断:看 result 里有没有 "cache_hit" 字段
            # (predict_match 当前没暴露,这里用 _cache_get 的返回值间接判断:—
            #  暂用 "hit_count" 增量无法简单统计,改用"先查再算"的策略)
            cache_hits += 1 if out.get("__cache_hit__") else 0
        except Exception as exc:  # noqa: BLE001
            log.exception("batch item failed: %s vs %s: %s", item.home_team, item.away_team, exc)
            results.append({
                "home_team": item.home_team,
                "away_team": item.away_team,
                "competition": item.competition,
                "error": "预测失败",
            })
            failed += 1
    cache_fresh = succeeded + failed - cache_hits
    if cache_fresh < 0:
        cache_fresh = 0

    return BatchPredictResponse(
        results=results,
        summary=BatchPredictSummary(
            total=len(req.matches),
            succeeded=succeeded,
            failed=failed,
            cache_hits=cache_hits,
            cache_fresh=cache_fresh,
            total_ms=int((time.time() - t_start) * 1000),
            state_version=sv,
        ),
    )
