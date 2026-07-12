"""赔率价值分析 API 路由 (Phase 6 + Phase 8: 鉴权 + 使用次数)。"""
from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth.dependencies import UserContext, get_optional_user
from ..auth.usage_guard import (
    USAGE_TYPE_ODDS_ANALYSIS,
    check_and_consume,
)
from ..core.config import PROCESSED_DIR
from ..db.database import get_db
from ..schemas.odds import (
    MarketOdds,
    MatchOddsResponse,
    OddsAnalyzeRequest,
    OddsAnalyzeResponse,
    OddsHealthResponse,
    ProvidersResponse,
    ValueReportResponse,
)
from ..services import odds_service
from ..user import user_storage

log = logging.getLogger(__name__)
router = APIRouter(tags=["odds"])


def _new_analysis_id() -> str:
    return f"odd_{secrets.token_hex(8)}"


def _require_db(db: Optional[Session]) -> None:
    if db is None:
        raise HTTPException(status_code=503, detail="后端数据库不可用，请先生成 SQLite。")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@router.get("/odds/health", response_model=OddsHealthResponse, summary="赔率服务健康检查")
def health() -> OddsHealthResponse:
    return OddsHealthResponse(
        status="ok",
        service="football-quant-ai-odds",
        note=(
            "赔率必须来自真实数据源或用户手动输入。"
            "EV / Edge / Kelly 仅作为数据分析参考，不构成投注建议。"
        ),
        extra={"disclaimer": odds_service.DISCLAIMER},
    )


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------
@router.get("/odds/providers", response_model=ProvidersResponse, summary="支持的赔率提供方")
def providers() -> ProvidersResponse:
    return odds_service.list_providers()


# ---------------------------------------------------------------------------
# Match odds lookup
# ---------------------------------------------------------------------------
@router.get("/odds/match", response_model=MatchOddsResponse, summary="读取某场比赛的赔率")
def get_match_odds(
    competition: str = Query(..., description="赛事名"),
    home_team: str = Query(..., description="主队名"),
    away_team: str = Query(..., description="客队名"),
    match_date: Optional[str] = Query(None, description="比赛日期 YYYY-MM-DD"),
    odds_provider: str = Query("market_average", description="赔率提供方"),
    db: Optional[Session] = Depends(get_db),
) -> MatchOddsResponse:
    _require_db(db)
    try:
        result = odds_service.get_match_odds(
            db,
            competition=competition,
            home_team=home_team,
            away_team=away_team,
            match_date=match_date,
            odds_provider=odds_provider,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("get_match_odds failed: %s", exc)
        raise HTTPException(status_code=500, detail="读取比赛赔率失败")
    mo = result.get("market_odds") or {}
    return MatchOddsResponse(
        found=bool(result.get("found")),
        competition=result.get("competition"),
        home_team=result.get("home_team"),
        away_team=result.get("away_team"),
        match_date=result.get("match_date"),
        odds_provider=str(result.get("odds_provider") or "market_average"),
        market_odds=MarketOdds(home=mo.get("home"), draw=mo.get("draw"), away=mo.get("away")),
        raw_odds=result.get("raw_odds") or {},
        missing_fields=result.get("missing_fields") or [],
        note=result.get("note") or "",
    )


# ---------------------------------------------------------------------------
# Analyze
# ---------------------------------------------------------------------------
@router.post(
    "/odds/analyze",
    response_model=OddsAnalyzeResponse,
    summary="对一场比赛跑赔率价值分析",
    description=(
        "结合第四/五阶段的模型概率与市场赔率，计算 EV / Edge / Kelly "
        "理论资金暴露参考与价值信号等级。所有结果仅作为数据分析参考，"
        "不构成投注建议。\n\n登录用户会按套餐统计每日使用次数；未登录也可直接调用。"
    ),
)
def analyze(
    req: OddsAnalyzeRequest,
    db: Optional[Session] = Depends(get_db),
    ctx: UserContext = Depends(get_optional_user),
) -> OddsAnalyzeResponse:
    _require_db(db)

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

    if ctx.is_authenticated():
        check_and_consume(
            user=ctx,
            usage_type=USAGE_TYPE_ODDS_ANALYSIS,
            resource_id=f"{req.competition}|{req.home_team}|{req.away_team}",
            endpoint="/api/odds/analyze",
        )

    try:
        result = odds_service.analyze_odds_value(db, req)
    except odds_service.OddsError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        log.exception("analyze_odds_value failed: %s", exc)
        raise HTTPException(status_code=500, detail="赔率价值分析失败")

    # 写入 odds_analysis_history（仅登录用户）
    if ctx.is_authenticated():
        try:
            mo = result.market_odds
            ev_dump = {k: v.model_dump() if hasattr(v, "model_dump") else v for k, v in (result.ev or {}).items()}
            kelly_dump = {k: v.model_dump() if hasattr(v, "model_dump") else v for k, v in (result.kelly or {}).items()}
            vs_dump = result.value_signal.model_dump() if result.value_signal else None
            user_storage.insert_odds_analysis_history(
                analysis_id=_new_analysis_id(),
                user_id=ctx.user_id,
                payload={
                    "competition": result.competition,
                    "home_team": result.home_team,
                    "away_team": result.away_team,
                    "match_date": result.match_date,
                    "odds_provider": result.odds_provider,
                    "home_odds": mo.home if mo else None,
                    "draw_odds": mo.draw if mo else None,
                    "away_odds": mo.away if mo else None,
                    "model_probabilities": result.model_probabilities,
                    "ev": ev_dump,
                    "kelly": kelly_dump,
                    "value_signal": vs_dump,
                    "explanation": result.explanation,
                },
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("insert_odds_analysis_history failed: %s", exc)

    return result


# ---------------------------------------------------------------------------
# Value report
# ---------------------------------------------------------------------------
@router.get("/odds/report", response_model=ValueReportResponse, summary="读取赔率价值回测报告")
def value_report() -> ValueReportResponse:
    path = Path(PROCESSED_DIR) / "value_report.md"
    if not path.exists():
        md = (
            "# Football Quant AI 赔率价值分析报告\n\n"
            "## 状态\n\n"
            "尚未生成赔率价值回测报告。\n\n"
            "请运行以下命令：\n\n"
            "```bash\n"
            "python backend/scripts/run_odds_backtest.py \\\n"
            "  --competition \"Premier League\" \\\n"
            "  --season-start \"2018-2019\" \\\n"
            "  --season-end \"2023-2024\" \\\n"
            "  --model adaptive_ensemble \\\n"
            "  --odds-provider market_average\n"
            "```\n\n"
            "## 风险与限制\n\n"
            "- 历史回测结果不代表未来表现。\n"
            "- 本系统不提供任何保证性结果。\n"
            "- Kelly 输出只称为理论资金暴露参考，不构成投注建议。\n"
        )
        return ValueReportResponse(
            report_markdown=md,
            disclaimer=odds_service.DISCLAIMER,
            run_id=None,
            generated_at=None,
        )
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        log.warning("Failed to read %s: %s", path, exc)
        raise HTTPException(status_code=500, detail="读取报告失败")
    return ValueReportResponse(
        report_markdown=text,
        disclaimer=odds_service.DISCLAIMER,
        run_id=None,
        generated_at=None,
    )
