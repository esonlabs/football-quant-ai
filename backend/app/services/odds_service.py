"""赔率价值分析服务层 (Phase 6)。

负责：

1. 从 prediction_service 拿模型概率。
2. 接受"用户传入"或"数据库读取"两种赔率来源。
3. 调用 odds/* 各子模块：
   - odds_converter（格式换算）
   - implied_probability / overround（市场隐含概率 + 水位）
   - ev_calculator（EV / Edge）
   - kelly（理论资金暴露参考）
   - value_detector（价值信号）
   - odds_risk（风险评估）
   - odds_explain（中文解释）
4. 通过 odds_storage 持久化分析结果。
5. 在结果中始终附上免责声明。

合规：所有面向用户的解释都通过 `app.utils.compliance_text.scrub` 过滤。
"""
from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import repositories as repo
from ..db.database import get_engine
from ..odds import (
    ev_calculator,
    implied_probability,
    kelly,
    odds_converter,
    odds_explain,
    odds_risk,
    odds_storage,
    overround,
    value_detector,
)
from ..schemas.odds import (
    EVResult,
    ImpliedProbabilities,
    KellyResult,
    MarketOdds,
    OddsAnalyzeRequest,
    OddsAnalyzeResponse,
    ProvidersResponse,
    ValueSignal,
)
from ..schemas.prediction import PredictRequest
from ..utils import compliance_text
from . import prediction_service

log = logging.getLogger(__name__)


# 与 spec 完全一致
DISCLAIMER = (
    "本结果仅为数据分析参考，不构成投注建议。"
    "Kelly 输出只称为理论资金暴露参考，不构成任何实操建议。"
    "历史回测结果不代表未来表现。"
)


PROVIDER_DESCRIPTIONS = {
    "manual": "用户手动输入的赔率",
    "market_average": "数据库中所有可用的博彩公司赔率的平均值",
    "bet365": "Bet365 赔率（如数据库中存在 B365H/D/A 列）",
    "pinnacle": "Pinnacle 赔率（如数据库中存在 PH/PD/PA 列）",
    "william_hill": "William Hill 赔率（如数据库中存在 WHH/WHD/WHA 列）",
    "betway": "Betway 赔率（如数据库中存在 BWH/BWD/BWA 列）",
    "interwetten": "Interwetten 赔率（如数据库中存在 IWH/IWD/IWA 列）",
    "macauslot": "澳门彩票 (MacauSlot) 实时赔率（从 live_odds 数据表读取）",
}


class OddsError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def list_providers() -> ProvidersResponse:
    return ProvidersResponse(
        providers=list(PROVIDER_DESCRIPTIONS.keys()),
        descriptions=PROVIDER_DESCRIPTIONS,
    )


def analyze_odds_value(
    db: Session,
    req: OddsAnalyzeRequest,
) -> OddsAnalyzeResponse:
    """对一场比赛跑完整的"模型概率 vs 市场赔率"分析。"""
    _validate_request(req)
    # Ensure storage tables exist before any write
    odds_storage.ensure_tables(get_engine())

    # 1) 模型概率
    model_probs, confidence, feature_quality = _get_model_probabilities(db, req)

    # 2) 赔率：用户传入 > 数据库读取
    market_odds, raw_odds, source, missing = _resolve_market_odds(db, req)

    if not market_odds or all(v is None for v in (market_odds.home, market_odds.draw, market_odds.away)):
        # 无赔率也要返回，但所有 EV/Kelly 都标记为 unavailable
        return _empty_response(req, model_probs, confidence, missing, "数据库与请求中均无赔率，无法计算 EV。")

    # 3) 隐含概率 + overround
    home_odds = market_odds.home
    draw_odds = market_odds.draw
    away_odds = market_odds.away
    full = implied_probability.full_implied(home_odds, draw_odds, away_odds)
    normalized = full["normalized"]
    overround_value = full["overround"]
    overround_status = full["overround_status"]
    implied_obj = ImpliedProbabilities(
        raw=full["raw"],
        normalized=normalized,
        overround=overround_value,
        market_margin=full["market_margin"],
        overround_status=overround_status,
    )

    # 4) EV
    ev_blocks = ev_calculator.calculate_all_ev(
        model_probabilities={"home": model_probs.get("home"), "draw": model_probs.get("draw"), "away": model_probs.get("away")},
        market_odds={"home": home_odds, "draw": draw_odds, "away": away_odds},
        normalized_implied=normalized,
    )
    ev_out: dict[str, EVResult] = {}
    for outcome, blk in ev_blocks.items():
        ev_out[outcome] = EVResult(
            edge=blk.get("edge"),
            ev=blk.get("ev"),
            ev_percent=(f"{(blk.get('ev') or 0) * 100:.2f}%" if blk.get("ev") is not None else None),
            is_positive_ev=bool(blk.get("is_positive_ev")),
            model_probability=model_probs.get(outcome),
            market_odds={"home": home_odds, "draw": draw_odds, "away": away_odds}.get(outcome),
            implied_probability=normalized.get(outcome),
            note=blk.get("note", ""),
        )

    # 5) Kelly
    kelly_blocks = kelly.calculate_all_kelly(
        model_probabilities={"home": model_probs.get("home"), "draw": model_probs.get("draw"), "away": model_probs.get("away")},
        market_odds={"home": home_odds, "draw": draw_odds, "away": away_odds},
        ev_results=ev_blocks,
        overround=overround_value,
        confidence=confidence,
        kelly_multiplier=req.kelly_multiplier,
        max_exposure=req.max_exposure,
    )
    kelly_out: dict[str, KellyResult] = {}
    for outcome, blk in kelly_blocks.items():
        kelly_out[outcome] = KellyResult(
            raw_kelly=float(blk.get("raw_kelly", 0.0) or 0.0),
            fractional_kelly=float(blk.get("fractional_kelly", 0.0) or 0.0),
            capped_fraction=float(blk.get("capped_fraction", 0.0) or 0.0),
            exposure_percent=str(blk.get("exposure_percent", "0.00%")),
            risk_level=str(blk.get("risk_level", "none")),
            note=compliance_text.scrub(str(blk.get("note", ""))),
        )

    # 6) 价值信号
    signal_block = value_detector.detect_value_signal(
        model_probabilities={"home": model_probs.get("home"), "draw": model_probs.get("draw"), "away": model_probs.get("away")},
        market_odds={"home": home_odds, "draw": draw_odds, "away": away_odds},
        normalized_implied=normalized,
        confidence=confidence,
        feature_quality=feature_quality,
        sample_size=int((feature_quality or {}).get("home_matches_available") or 0) +
                     int((feature_quality or {}).get("away_matches_available") or 0),
        overround=overround_value,
    )
    value_signal = ValueSignal(
        best_value_outcome=signal_block.get("best_value_outcome"),
        signal_level=signal_block.get("signal_level", "no_signal"),
        reason=compliance_text.scrub(signal_block.get("reason", "")),
        warnings=[compliance_text.scrub(w) for w in signal_block.get("warnings", [])],
    )

    # 7) 风险评估
    risk_block = odds_risk.assess_risk(
        home_odds=home_odds,
        draw_odds=draw_odds,
        away_odds=away_odds,
        overround=overround_value,
        missing_fields=missing,
        confidence=confidence,
    )

    # 8) 中文解释
    best_outcome = value_signal.best_value_outcome
    best_outcome_key = {"H": "home", "D": "draw", "A": "away"}.get(best_outcome or "")
    best_kelly_block = kelly_blocks.get(best_outcome_key) if best_outcome_key else None
    best_ev_block = ev_blocks.get(best_outcome_key) if best_outcome_key else None
    explanation = odds_explain.explain_overall(
        model_probabilities={"home": model_probs.get("home"), "draw": model_probs.get("draw"), "away": model_probs.get("away")},
        normalized_implied=normalized,
        ev_results=ev_blocks,
        kelly_results=kelly_blocks,
        best_outcome=best_outcome,
        signal_level=value_signal.signal_level,
        warnings=(risk_block.get("warnings") or []) + (value_signal.warnings or []),
        disclaimer=DISCLAIMER,
    )
    explanation = compliance_text.scrub(explanation)
    # 9) 持久化
    _persist_analysis(
        db=db,
        req=req,
        model_probs=model_probs,
        market_odds=market_odds,
        ev_out=ev_out,
        kelly_out=kelly_out,
        signal=value_signal,
        explanation=explanation,
        overround=overround_value,
    )

    return OddsAnalyzeResponse(
        competition=req.competition,
        home_team=req.home_team,
        away_team=req.away_team,
        match_date=req.match_date,
        odds_provider=req.odds_provider,
        odds_available=True,
        odds_source=source,
        missing_odds_fields=missing,
        market_odds=market_odds,
        market_odds_normalized=normalized,
        model_probabilities=model_probs,
        confidence=confidence,
        implied_probabilities=implied_obj,
        ev=ev_out,
        kelly=kelly_out,
        value_signal=value_signal,
        explanation=explanation,
        disclaimer=DISCLAIMER,
        warnings=risk_block.get("warnings") or [],
        odds_quality=risk_block.get("overround_status", "ok"),
    )


def _get_live_odds_for_provider(
    db: Session,
    provider: str,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> Optional[dict[str, float]]:
    try:
        sql_fix = text("""
            SELECT provider_match_id FROM fixtures_enriched
            WHERE provider = :provider
              AND (LOWER(home_team) = LOWER(:home_team) OR LOWER(:home_team) LIKE '%' || LOWER(home_team) || '%')
              AND (LOWER(away_team) = LOWER(:away_team) OR LOWER(:away_team) LIKE '%' || LOWER(away_team) || '%')
              AND (:match_date IS NULL OR match_date = :match_date)
            LIMIT 1
        """)
        row_fix = db.execute(sql_fix, {
            "provider": provider,
            "home_team": home_team,
            "away_team": away_team,
            "match_date": match_date
        }).fetchone()
        
        pmid = None
        if row_fix:
            pmid = row_fix[0]
        else:
            from ..enrichment import enrichment_service
            fixture = enrichment_service._best_effort_fixture(competition, home_team, away_team, match_date)
            pmid = fixture.get("provider_match_id") if fixture else None
            
        if not pmid:
            return None
            
        sql_odds = text("""
            SELECT home_odds, draw_odds, away_odds FROM live_odds
            WHERE provider = :provider AND provider_match_id = :pmid AND market_type = '1x2'
            ORDER BY odds_timestamp DESC, id DESC LIMIT 1
        """)
        row_odds = db.execute(sql_odds, {"provider": provider, "pmid": pmid}).fetchone()
        if row_odds and row_odds[0] is not None and row_odds[1] is not None and row_odds[2] is not None:
            return {
                "home": float(row_odds[0]),
                "draw": float(row_odds[1]),
                "away": float(row_odds[2])
            }
    except Exception as e:
        log.warning("Failed to query live_odds for provider %s: %s", provider, e)
    return None


def get_match_odds(
    db: Session,
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
    odds_provider: str = "market_average",
) -> dict[str, Any]:
    """Read odds for a specific match from the DB (or the matches table)."""
    if odds_provider == "macauslot":
        live_odds = _get_live_odds_for_provider(db, "macauslot", competition, home_team, away_team, match_date)
        if live_odds:
            return {
                "found": True,
                "competition": competition,
                "home_team": home_team,
                "away_team": away_team,
                "match_date": match_date,
                "odds_provider": "macauslot",
                "market_odds": live_odds,
                "raw_odds": {},
                "missing_fields": [],
                "note": "",
            }
        else:
            return {
                "found": False,
                "missing_fields": ["home_odds", "draw_odds", "away_odds"],
                "note": "数据库中未找到这场比赛的澳门彩票实时赔率。请先同步数据。",
            }

    matches = repo.list_matches(
        db,
        competition=competition,
        limit=20,
        offset=0,
    )
    target = None
    for it in matches["items"]:
        if (it.get("home_team") == home_team
                and it.get("away_team") == away_team
                and (match_date is None or it.get("match_date") == match_date)):
            target = it
            break
    if not target:
        return {
            "found": False,
            "missing_fields": ["home_odds", "draw_odds", "away_odds"],
            "note": "数据库中未找到这场比赛或没有可用的赔率。",
        }
    # 优先使用标准化字段；如果缺失则尝试博彩公司列
    home_o = target.get("home_odds")
    draw_o = target.get("draw_odds")
    away_o = target.get("away_odds")
    raw = {
        "bet365": _extract_bookmaker(target, ("B365H", "B365D", "B365A")),
        "pinnacle": _extract_bookmaker(target, ("PH", "PD", "PA")),
        "william_hill": _extract_bookmaker(target, ("WHH", "WHD", "WHA")),
        "betway": _extract_bookmaker(target, ("BWH", "BWD", "BWA")),
        "interwetten": _extract_bookmaker(target, ("IWH", "IWD", "IWA")),
    }
    missing: list[str] = []
    if home_o is None:
        missing.append("home_odds")
    if draw_o is None:
        missing.append("draw_odds")
    if away_o is None:
        missing.append("away_odds")
    # market_average 是数据库中所有非空博彩公司赔率的逐项均值
    if odds_provider == "market_average":
        avg = _market_average(raw)
        home_o = home_o if home_o is not None else avg["home"]
        draw_o = draw_o if draw_o is not None else avg["draw"]
        away_o = away_o if away_o is not None else avg["away"]
    else:
        specific = raw.get(odds_provider) or {}
        home_o = home_o if home_o is not None else specific.get("home")
        draw_o = draw_o if draw_o is not None else specific.get("draw")
        away_o = away_o if away_o is not None else specific.get("away")
    if home_o is not None:
        missing = [m for m in missing if m != "home_odds"]
    if draw_o is not None:
        missing = [m for m in missing if m != "draw_odds"]
    if away_o is not None:
        missing = [m for m in missing if m != "away_odds"]
    return {
        "found": True,
        "competition": target.get("competition"),
        "home_team": target.get("home_team"),
        "away_team": target.get("away_team"),
        "match_date": target.get("match_date"),
        "odds_provider": odds_provider,
        "market_odds": {"home": home_o, "draw": draw_o, "away": away_o},
        "raw_odds": raw,
        "missing_fields": missing,
        "note": "" if not missing else f"以下字段缺失：{', '.join(missing)}。",
    }


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------
def _validate_request(req: OddsAnalyzeRequest) -> None:
    if not req.competition or not req.home_team or not req.away_team:
        raise OddsError("competition / home_team / away_team 不能为空")
    if req.home_team == req.away_team:
        raise OddsError("主队和客队不能相同")
    if req.kelly_multiplier <= 0 or req.kelly_multiplier > 1:
        raise OddsError("kelly_multiplier 必须在 (0, 1] 之间")
    if req.max_exposure <= 0 or req.max_exposure > 0.1:
        raise OddsError("max_exposure 必须在 (0, 0.1] 之间")


def _get_model_probabilities(
    db: Session,
    req: OddsAnalyzeRequest,
) -> tuple[dict[str, Optional[float]], Optional[str], Optional[dict[str, Any]]]:
    """Run /api/predict-equivalent logic to get model probabilities."""
    try:
        predict_resp = prediction_service.predict(
            db,
            PredictRequest(
                competition=req.competition,
                home_team=req.home_team,
                away_team=req.away_team,
                match_date=req.match_date,
            ),
        )
    except prediction_service.PredictError as exc:
        raise OddsError(str(exc), status_code=exc.status_code)
    except Exception as exc:  # noqa: BLE001
        log.exception("predict failed inside odds service: %s", exc)
        raise OddsError(f"模型概率生成失败: {exc}", status_code=500)

    model_probs = {
        "home": float(predict_resp.home_win_probability),
        "draw": float(predict_resp.draw_probability),
        "away": float(predict_resp.away_win_probability),
    }
    confidence = predict_resp.confidence
    feature_quality = None
    if predict_resp.feature_quality is not None:
        feature_quality = predict_resp.feature_quality.model_dump()
    return model_probs, confidence, feature_quality


def _resolve_market_odds(
    db: Session,
    req: OddsAnalyzeRequest,
) -> tuple[MarketOdds, dict[str, dict[str, Optional[float]]], str, list[str]]:
    """Decide which market odds to use.

    Priority: user-supplied `market_odds` > DB-read.
    """
    missing: list[str] = []
    # 1) 用户传入
    if req.market_odds and (req.market_odds.home or req.market_odds.draw or req.market_odds.away):
        # 验证
        for f in ("home", "draw", "away"):
            v = getattr(req.market_odds, f)
            if v is None:
                missing.append(f"{f}_odds")
            else:
                ok = odds_converter.decimal_to_probability(v)
                if ok is None:
                    raise OddsError(f"{f}_odds 必须是 > 1.0 的十进制赔率")
        return req.market_odds, {}, "manual", missing
    # 2) 数据库读取：先尝试 live_odds 表（第七阶段），若 fresh 才使用；
    #    否则降级到历史比赛赔率（football-data.co.uk 的标准字段）。
    live = _try_live_odds(
        db,
        competition=req.competition,
        home_team=req.home_team,
        away_team=req.away_team,
        match_date=req.match_date,
    )
    if live is not None:
        return (
            MarketOdds(home=live["home"], draw=live["draw"], away=live["away"]),
            {},
            "live_odds",
            [],
        )
    db_result = get_match_odds(
        db,
        competition=req.competition,
        home_team=req.home_team,
        away_team=req.away_team,
        match_date=req.match_date,
        odds_provider=req.odds_provider,
    )
    if not db_result.get("found"):
        empty = MarketOdds(home=None, draw=None, away=None)
        return empty, {}, "unavailable", ["home_odds", "draw_odds", "away_odds"]
    mo = db_result.get("market_odds") or {}
    return (
        MarketOdds(home=mo.get("home"), draw=mo.get("draw"), away=mo.get("away")),
        db_result.get("raw_odds") or {},
        "database",
        db_result.get("missing_fields") or [],
    )


def _extract_bookmaker(row: dict[str, Any], columns: tuple[str, str, str]) -> dict[str, Optional[float]]:
    out = {"home": None, "draw": None, "away": None}
    for label, col in zip(("home", "draw", "away"), columns):
        v = row.get(col.lower()) if col.lower() in row else row.get(col)
        if v is None:
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isnan(f) or math.isinf(f) or f < 1.01:
            continue
        out[label] = f
    return out


def _market_average(raw: dict[str, dict[str, Optional[float]]]) -> dict[str, Optional[float]]:
    """Compute per-outcome mean across all non-None bookmakers."""
    sums = {"home": 0.0, "draw": 0.0, "away": 0.0}
    counts = {"home": 0, "draw": 0, "away": 0}
    for book, vals in raw.items():
        for k in ("home", "draw", "away"):
            v = vals.get(k)
            if v is None:
                continue
            sums[k] += float(v)
            counts[k] += 1
    return {
        "home": (sums["home"] / counts["home"]) if counts["home"] else None,
        "draw": (sums["draw"] / counts["draw"]) if counts["draw"] else None,
        "away": (sums["away"] / counts["away"]) if counts["away"] else None,
    }


def _try_live_odds(
    db: Session,
    *,
    competition: str,
    home_team: str,
    away_team: str,
    match_date: Optional[str],
) -> Optional[dict[str, float]]:
    """Look up fresh live_odds from the Phase 7 enrichment table.

    Returns a dict {home, draw, away} when at least one bookmaker
    has a fresh odds row, else None. The freshness window is
    `LIVE_ODDS_STALE_MINUTES` (default 30).
    """
    try:
        from ..enrichment import live_odds_service
        agg = live_odds_service.aggregate_odds(
            competition=competition, match_date=match_date,
        )
        avg = (agg or {}).get("market_average") or {}
        if not avg or not avg.get("home_odds") or not avg.get("draw_odds") or not avg.get("away_odds"):
            return None
        if (agg.get("freshness") or "unknown") != "fresh":
            return None
        return {
            "home": float(avg["home_odds"]),
            "draw": float(avg["draw_odds"]),
            "away": float(avg["away_odds"]),
        }
    except Exception as exc:  # noqa: BLE001
        log.debug("live_odds lookup failed: %s", exc)
        return None


def _empty_response(
    req: OddsAnalyzeRequest,
    model_probs: dict[str, Optional[float]],
    confidence: Optional[str],
    missing: list[str],
    note: str,
) -> OddsAnalyzeResponse:
    empty_market = MarketOdds(home=None, draw=None, away=None)
    return OddsAnalyzeResponse(
        competition=req.competition,
        home_team=req.home_team,
        away_team=req.away_team,
        match_date=req.match_date,
        odds_provider=req.odds_provider,
        odds_available=False,
        odds_source="unavailable",
        missing_odds_fields=missing or ["home_odds", "draw_odds", "away_odds"],
        market_odds=empty_market,
        market_odds_normalized={"home": None, "draw": None, "away": None},
        model_probabilities=model_probs,
        confidence=confidence,
        implied_probabilities=None,
        ev={},
        kelly={},
        value_signal=ValueSignal(
            best_value_outcome=None,
            signal_level="no_signal",
            reason=compliance_text.scrub(note),
            warnings=["本系统不会用任何默认值填充赔率。请提供真实赔率或使用支持赔率的历史比赛。"],
        ),
        explanation=compliance_text.scrub(
            f"{note} 本结果仅为数据分析参考，不构成投注建议。"
        ),
        disclaimer=DISCLAIMER,
        warnings=["缺少真实赔率，无法进行价值分析。"],
        odds_quality="abnormal",
    )


def _persist_analysis(
    *,
    db: Session,
    req: OddsAnalyzeRequest,
    model_probs: dict[str, Optional[float]],
    market_odds: MarketOdds,
    ev_out: dict[str, EVResult],
    kelly_out: dict[str, KellyResult],
    signal: ValueSignal,
    explanation: str,
    overround: Optional[float],
) -> None:
    try:
        odds_storage.insert_value_analysis(
            db,
            {
                "analysis_id": _new_analysis_id(),
                "competition": req.competition,
                "match_date": req.match_date,
                "home_team": req.home_team,
                "away_team": req.away_team,
                "odds_provider": req.odds_provider,
                "model_home_probability": model_probs.get("home"),
                "model_draw_probability": model_probs.get("draw"),
                "model_away_probability": model_probs.get("away"),
                "home_odds": market_odds.home,
                "draw_odds": market_odds.draw,
                "away_odds": market_odds.away,
                "home_edge": (ev_out.get("home").edge if ev_out.get("home") else None),
                "draw_edge": (ev_out.get("draw").edge if ev_out.get("draw") else None),
                "away_edge": (ev_out.get("away").edge if ev_out.get("away") else None),
                "home_ev": (ev_out.get("home").ev if ev_out.get("home") else None),
                "draw_ev": (ev_out.get("draw").ev if ev_out.get("draw") else None),
                "away_ev": (ev_out.get("away").ev if ev_out.get("away") else None),
                "home_kelly_fraction": (kelly_out.get("home").capped_fraction if kelly_out.get("home") else None),
                "draw_kelly_fraction": (kelly_out.get("draw").capped_fraction if kelly_out.get("draw") else None),
                "away_kelly_fraction": (kelly_out.get("away").capped_fraction if kelly_out.get("away") else None),
                "best_value_outcome": signal.best_value_outcome,
                "signal_level": signal.signal_level,
                "risk_level": _max_risk_level(kelly_out),
                "explanation": explanation,
                "created_at": datetime.utcnow().isoformat(timespec="seconds"),
            },
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("Failed to persist odds value analysis: %s", exc)


def _max_risk_level(kelly_out: dict[str, KellyResult]) -> str:
    order = {"none": 0, "low": 1, "medium": 2, "high": 3, "avoid": 4}
    best = "none"
    for k in kelly_out.values():
        lvl = k.risk_level or "none"
        if order.get(lvl, 0) > order.get(best, 0):
            best = lvl
    return best


def _new_analysis_id() -> str:
    return f"ova_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
