"""World Cup 预测 API。

POST /api/predict_worldcup/match
- 入参:home_team, away_team, season, match_date(可选)
- 复用 state.predict_match,默认使用 adaptive_ensemble
- 返回:probs + ELO + stage + state_version

差别于 /api/predict_v2:
- 默认自适应模型 + 加 stage 上下文(给前端 stage 显示)
- season 可选(给"接下来这届"显示用)

GET /api/predict_worldcup/next
- 入参:可选 season(默认下一届 = 2026)
- 返回:该届小组赛 + 淘汰赛的所有比赛预测(从 SQLite 拉真实比赛,逐场 predict)
"""
from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from ..db.database import get_engine
from ..models.state import predict_match

log = logging.getLogger(__name__)
router = APIRouter(prefix="/predict_worldcup", tags=["predict-worldcup"])


class WCPredictRequest(BaseModel):
    home_team: str = Field(..., min_length=1)
    away_team: str = Field(..., min_length=1)
    season: Optional[str] = Field(None, description="如 '2018' 或 '2022',可选")
    match_date: Optional[str] = Field(None, description="YYYY-MM-DD,可选")

    @model_validator(mode="after")
    def validate_distinct_teams(self):
        if self.home_team.strip().casefold() == self.away_team.strip().casefold():
            raise ValueError("主队和客队不能相同")
        return self


class WCPredictNextRequest(BaseModel):
    season: str = Field(..., description="例如 '2018' / '2022' / '2026'")
    max_matches: int = Field(64, ge=1, le=200)


@router.post(
    "/match",
    summary="单场 World Cup 比赛预测",
    description=(
        "用 model_state 持久化的 adaptive_ensemble + 温度校准,预测一场 World Cup 比赛。"
        "season / match_date 必填(若不填,模型会按 today 算历史)。\n\n"
        "**注意**:本结果仅为数据分析参考,不构成投注建议。"
    ),
)
def predict_worldcup_match(req: WCPredictRequest) -> dict[str, Any]:
    md = req.match_date
    if not md and req.season:
        # 用赛季首日作为默认(7 月)
        md = f"{req.season}-07-01"
    try:
        out = predict_match(
            home_team=req.home_team,
            away_team=req.away_team,
            competition="World Cup",
            match_date=md,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"模型状态未初始化:{exc}。请先运行 export_model_state.py。",
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("predict_worldcup_match failed: %s", exc)
        raise HTTPException(status_code=500, detail="预测失败")
    if out.get("error"):
        raise HTTPException(
            status_code=404,
            detail={"error": out["error"], "suggestions": out.get("suggestions", [])},
        )
    # 加 season / match_date 上下文(预测完回填)
    out["query_season"] = req.season
    return out


@router.post(
    "/next",
    summary="批量预测某届 World Cup 比赛",
    description=(
        "传入 season(例如 '2018' / '2022' / '2026'),批量预测该届所有比赛(小组 + 淘汰)。\n"
        "每场走 state.predict_match,自动用 cache + 温度校准。\n"
        "返回:results(list) + summary(总耗时 / 命中数 / 失败数 / state_version)"
    ),
)
def predict_worldcup_season(req: WCPredictNextRequest) -> dict[str, Any]:
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="数据库未连接")
    t_start = time.time()
    with engine.connect() as conn:
        # 取该 season 的所有 World Cup 比赛(按日期排序)
        rows = conn.execute(text("""
            SELECT m.match_date, home.name AS home_team, away.name AS away_team,
                   m.round AS stage, m.home_score, m.away_score
            FROM matches m
            JOIN teams home ON home.id = m.home_team_id
            JOIN teams away ON away.id = m.away_team_id
            WHERE m.competition_id = (SELECT id FROM competitions WHERE name = 'World Cup')
              AND m.season = :s
              AND m.home_team_id IS NOT NULL AND m.away_team_id IS NOT NULL
              AND m.match_date IS NOT NULL
              AND home.name NOT LIKE '(TBD-%'
              AND away.name NOT LIKE '(TBD-%'
            ORDER BY m.match_date, m.id
            LIMIT :lim
        """), {"s": req.season, "lim": req.max_matches}).fetchall()

    if not rows:
        raise HTTPException(status_code=404, detail=f"未找到 season '{req.season}' 的 World Cup 比赛")

    results: list[dict[str, Any]] = []
    failed = 0
    for r in rows:
        md, ht, at, stage, hs, as_ = r[0], r[1], r[2], r[3], r[4], r[5]
        try:
            out = predict_match(
                home_team=ht, away_team=at, competition="World Cup", match_date=str(md)[:10],
            )
            if out.get("error"):
                failed += 1
                continue
            out["stage"] = stage
            out["actual_result"] = (
                "H" if hs is not None and as_ is not None and hs > as_ else
                "A" if hs is not None and as_ is not None and hs < as_ else
                "D" if hs is not None and as_ is not None and hs == as_ else None
            )
            results.append(out)
        except Exception as exc:  # noqa: BLE001
            log.warning("predict failed for %s vs %s: %s", ht, at, exc)
            failed += 1

    return {
        "season": req.season,
        "results": results,
        "summary": {
            "total": len(rows),
            "succeeded": len(results),
            "failed": failed,
            "total_ms": int((time.time() - t_start) * 1000),
            "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "state_version": (results[0].get("state_version") if results else None),
        },
    }
