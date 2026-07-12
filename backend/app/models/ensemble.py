"""Ensemble combiner for Elo, Poisson and Dixon-Coles.

Default weights are Elo=0.30, Poisson=0.35, Dixon-Coles=0.35. If a
model returned a "fallback" or unusable result, its weight is
removed and the rest re-normalized.

The combiner also computes a confidence label (low / medium / high)
and a Chinese-language explanation string for the final response.

第四阶段新增：
- 特征层概率修正（Feature Adjustment Layer）
  对模型集成结果做小幅校准，最大调整幅度 6%。
  不会粗暴覆盖原模型；数据不足或波动大时降低调整幅度。
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from ..utils.probability import normalize_three
from .dixon_coles import DixonColesResult
from .elo import EloState, predict_three_way
from .poisson_model import LeagueStats, TeamStrength, predict as poisson_predict

log = logging.getLogger(__name__)


# Default weights for the three models.
DEFAULT_WEIGHTS: dict[str, float] = {
    "elo": 0.30,
    "poisson": 0.35,
    "dixon_coles": 0.35,
}

COMPONENT_MODELS: tuple[str, ...] = ("elo", "poisson", "dixon_coles")
LEGACY_WRAPPER_MODELS: frozenset[str] = frozenset({"feature_adjusted_ensemble", "ensemble"})
ADAPTIVE_EXCLUDE_LOG_LOSS_GAP = 0.025
ADAPTIVE_SOFTMAX_TEMPERATURE = 0.012

# 第四阶段：特征层最大概率移动（绝对值）
MAX_PROBABILITY_SHIFT = 0.06


@dataclass
class EnsembleResult:
    home_win: float
    draw: float
    away_win: float
    confidence: str
    explanation: str
    model_breakdown: dict[str, dict[str, float]]
    weights_used: dict[str, float]
    notes: list[str]
    # 第四阶段：修正前/后概率
    pre_adjustment: dict[str, float]
    adjustment_score: Optional[float] = None
    adjustment_reason: str = ""


def _weighted_three_way(
    probs: dict[str, dict[str, float]],
    weights: dict[str, float],
) -> tuple[float, float, float]:
    """Weighted average of three-way probs from several models."""
    keys = [k for k in probs if weights.get(k, 0) > 0]
    if not keys:
        return 1.0 / 3, 1.0 / 3, 1.0 / 3
    h = sum(probs[k]["home_win"] * weights[k] for k in keys)
    d = sum(probs[k]["draw"] * weights[k] for k in keys)
    a = sum(probs[k]["away_win"] * weights[k] for k in keys)
    return normalize_three(h, d, a)


def _normalize_weights(weights: Mapping[str, float]) -> dict[str, float]:
    cleaned = {
        k: max(0.0, float(weights.get(k, 0.0)))
        for k in COMPONENT_MODELS
    }
    total = sum(cleaned.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: v / total for k, v in cleaned.items()}


def _extract_log_loss_metric(entry: Any) -> Optional[float]:
    if isinstance(entry, Mapping):
        for key in ("log_loss_after", "log_loss", "loss"):
            value = _safe_float(entry.get(key))
            if value is not None:
                return value
        return None
    return _safe_float(entry)


def adaptive_weights_from_log_loss(
    metrics: Optional[Mapping[str, Any]],
    *,
    fallback: Optional[Mapping[str, float]] = None,
    exclude_gap: float = ADAPTIVE_EXCLUDE_LOG_LOSS_GAP,
    temperature: float = ADAPTIVE_SOFTMAX_TEMPERATURE,
) -> dict[str, float]:
    """Build component weights from historical log loss.

    Lower log loss is better. Wrapper models such as
    ``feature_adjusted_ensemble`` are deliberately ignored here: they are not
    independent component signals and the stored backtests show this layer is
    often worse than the simpler ensemble.
    """
    fallback_weights = _normalize_weights(fallback or DEFAULT_WEIGHTS)
    if not metrics:
        return fallback_weights

    losses: dict[str, float] = {}
    for model_name in COMPONENT_MODELS:
        loss = _extract_log_loss_metric(metrics.get(model_name))
        if loss is not None:
            losses[model_name] = loss

    if not losses:
        return fallback_weights

    best = min(losses.values())
    eligible = {
        model_name: loss
        for model_name, loss in losses.items()
        if loss - best <= exclude_gap
    }
    if not eligible:
        return fallback_weights

    raw: dict[str, float] = {model_name: 0.0 for model_name in COMPONENT_MODELS}
    temp = max(1e-6, float(temperature))
    for model_name, loss in eligible.items():
        raw[model_name] = math.exp(-(loss - best) / temp)
    return _normalize_weights(raw)


def _model_disagreement(probs: dict[str, dict[str, float]], weights: dict[str, float]) -> float:
    """Return a 0..1 disagreement score. 0 means all models agree on
    the most-likely outcome; 1 means they each pick a different one.
    """
    keys = [k for k in probs if weights.get(k, 0) > 0]
    if len(keys) < 2:
        return 0.0
    outcomes = []
    for k in keys:
        p = probs[k]
        idx = max(range(3), key=lambda i: [p["home_win"], p["draw"], p["away_win"]][i])
        outcomes.append(idx)
    if len(set(outcomes)) == 1:
        return 0.0
    if len(set(outcomes)) == len(outcomes):
        return 1.0
    return 0.5


def _classify_confidence(
    *,
    home_match_count: int,
    away_match_count: int,
    recent_home: int,
    recent_away: int,
    disagreement: float,
) -> str:
    if home_match_count < 20 or away_match_count < 20:
        return "low"
    if recent_home < 5 or recent_away < 5:
        return "low"
    if disagreement >= 0.8:
        return "low"
    if disagreement >= 0.5:
        return "medium"
    return "high"


def _chinese_explanation(
    home_team: str,
    away_team: str,
    p_home: float,
    p_draw: float,
    p_away: float,
    *,
    confidence: str,
    disagreement: float,
) -> str:
    """Build a short Chinese explanation string for the final response."""
    if p_home >= p_draw and p_home >= p_away:
        primary = "主胜"
    elif p_away >= p_draw:
        primary = "客胜"
    else:
        primary = "平局"
    p = max(p_home, p_draw, p_away)
    strength = "高" if p >= 0.55 else ("中等" if p >= 0.40 else "较低")
    if primary == "主胜":
        body = (
            f"模型更倾向{primary}，主队 {home_team} 在历史进攻或主场表现上略占优势，"
            f"客队 {away_team} 客场防守或进攻数据相对偏弱，"
            f"因此 {home_team} 赢球概率相对较高。"
        )
    elif primary == "客胜":
        body = (
            f"模型更倾向{primary}，客队 {away_team} 历史进攻或客场表现更强，"
            f"主队 {home_team} 主场数据相对偏弱，"
            f"因此 {away_team} 赢球概率相对较高。"
        )
    else:
        body = (
            f"双方近期表现接近，模型预测 {primary} 概率最高（{p:.0%}），"
            f"主队 {home_team} 与客队 {away_team} 实力较为均衡。"
        )
    if disagreement >= 0.5:
        body += "但不同模型之间分歧较大，置信度因此下降。"
    body += f"综合置信度：{strength}（{confidence}）。"
    return body


# ---------------------------------------------------------------------------
# 第四阶段：特征层概率修正
# ---------------------------------------------------------------------------
def _safe_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        x = float(v)
        if math.isnan(x) or math.isinf(x):
            return None
        return x
    except (TypeError, ValueError):
        return None


def apply_feature_adjustment(
    base_probs: tuple[float, float, float],
    *,
    matchup_features: Optional[Mapping[str, Any]] = None,
    feature_quality: Optional[Mapping[str, Any]] = None,
    max_shift: float = MAX_PROBABILITY_SHIFT,
) -> dict[str, Any]:
    """对集成后的三向概率做小幅修正。

    入参
    ----
    base_probs : (H, D, A)
    matchup_features : dict, 来自 feature_builder.build_matchup_features
    feature_quality : dict, 同上
    max_shift : float, 默认 0.06

    返回
    ----
    dict: 包含 before / after / adjustment_score / adjustment_reason / adjustment_applied / max_probability_shift
    """
    h, d, a = base_probs
    before = {"home_win": h, "draw": d, "away_win": a}
    if not matchup_features:
        return {
            "before_adjustment": before,
            "after_adjustment": before,
            "max_probability_shift": max_shift,
            "adjustment_score": None,
            "adjustment_reason": "未提供特征，跳过特征层修正。",
            "adjustment_applied": False,
        }

    pts = _safe_float(matchup_features.get("points_per_match_gap_last_5"))
    gf_gap = _safe_float(matchup_features.get("goals_for_gap_last_5"))
    ga_gap = _safe_float(matchup_features.get("goals_against_gap_last_5"))
    ha_gap = _safe_float(matchup_features.get("home_away_strength_gap"))
    elo_gap = _safe_float(matchup_features.get("decay_elo_gap"))

    # 缺太多关键值时不调整
    needed = [pts, gf_gap, ga_gap, ha_gap, elo_gap]
    n_avail = sum(1 for v in needed if v is not None)
    if n_avail < 2:
        return {
            "before_adjustment": before,
            "after_adjustment": before,
            "max_probability_shift": max_shift,
            "adjustment_score": None,
            "adjustment_reason": "关键特征缺失过多，未进行特征层修正。",
            "adjustment_applied": False,
        }

    # 数据质量衰减：可用样本越少，修正越保守
    quality_factor = 1.0
    if feature_quality:
        hm = int(feature_quality.get("home_matches_available") or 0)
        am = int(feature_quality.get("away_matches_available") or 0)
        if hm < 5 or am < 5:
            quality_factor *= 0.3
        elif hm < 10 or am < 10:
            quality_factor *= 0.6
    # 波动大：缩小调整
    vol_gap = _safe_float(matchup_features.get("form_volatility_gap"))
    if vol_gap is not None and abs(vol_gap) > 1.0:
        quality_factor *= 0.6

    # ELO gap 归一化（按 200 Elo 折算成 1.0）
    elo_norm = (elo_gap / 200.0) if elo_gap is not None else 0.0
    elo_norm = max(-1.0, min(1.0, elo_norm))

    score = (
        0.25 * (pts or 0.0)
        + 0.20 * (gf_gap or 0.0)
        - 0.20 * (ga_gap or 0.0)
        + 0.20 * (ha_gap or 0.0)
        + 0.15 * elo_norm
    )
    score *= quality_factor
    # 限制最大位移
    shift = max(-max_shift, min(max_shift, score * max_shift))
    # 平局：根据双方实力接近程度微调。差距越大，平局概率越小。
    elo_total = abs(elo_norm)
    draw_shift = -0.5 * shift - 0.02 * elo_total  # 都往同方向小调

    h2 = h + shift
    d2 = d + draw_shift
    a2 = a - shift
    h2, d2, a2 = normalize_three(h2, d2, a2)
    after = {"home_win": h2, "draw": d2, "away_win": a2}

    if shift > 0:
        direction = "主队"
    elif shift < 0:
        direction = "客队"
    else:
        direction = "平局"
    reason = (
        f"主队近期积分效率、进攻表现、主客场强度差与时间衰减 ELO 综合"
        f"{'支持' if score > 0 else '偏向客队' if score < 0 else '基本对等'}，"
        f"因此进行了小幅{'主胜' if shift > 0 else '客胜' if shift < 0 else ''}概率调整。"
    )
    # 简化为稳定的句式
    if score > 0:
        reason = (
            "主队近期积分效率、主场表现和时间衰减 ELO 均略优于客队，"
            "因此进行了小幅主胜概率上调。"
        )
    elif score < 0:
        reason = (
            "客队近期积分效率、客场表现或时间衰减 ELO 略优于主队，"
            "因此进行了小幅客胜概率上调。"
        )
    else:
        reason = "双方近期状态接近，未做实质性的概率调整。"

    return {
        "before_adjustment": before,
        "after_adjustment": after,
        "max_probability_shift": max_shift,
        "adjustment_score": round(score, 4),
        "adjustment_reason": reason + "（最大调整幅度 6%，不构成任何结果保证。）",
        "adjustment_applied": abs(shift) > 0.0005,
    }


def combine(
    *,
    home_team: str,
    away_team: str,
    elo_state: EloState,
    poisson_h: TeamStrength,
    poisson_a: TeamStrength,
    league: LeagueStats,
    dc_result: DixonColesResult,
    max_goals: int = 6,
    home_match_count: int = 0,
    away_match_count: int = 0,
    recent_home: int = 0,
    recent_away: int = 0,
    matchup_features: Optional[Mapping[str, Any]] = None,
    feature_quality: Optional[Mapping[str, Any]] = None,
) -> EnsembleResult:
    """Combine the three models with adaptive weights and confidence."""
    # 1) Elo three-way
    elo_probs = predict_three_way(elo_state, home_team, away_team)
    # 2) Poisson three-way
    poisson_out = poisson_predict(
        poisson_h, poisson_a, league, max_goals=max_goals,
    )
    poisson_probs = {
        "home_win": poisson_out["home_win"],
        "draw": poisson_out["draw"],
        "away_win": poisson_out["away_win"],
    }
    # 3) Dixon-Coles
    dc_probs = {
        "home_win": dc_result.home_win,
        "draw": dc_result.draw,
        "away_win": dc_result.away_win,
    }

    probs = {"elo": elo_probs, "poisson": poisson_probs, "dixon_coles": dc_probs}
    weights = dict(DEFAULT_WEIGHTS)
    if dc_result.backend == "poisson_correction_fallback":
        weights["dixon_coles"] = 0.15
        weights["poisson"] = 0.55
        total = sum(weights.values())
        weights = {k: v / total for k, v in weights.items()}

    h, d, a = _weighted_three_way(probs, weights)
    h, d, a = normalize_three(h, d, a)
    pre = {"home_win": h, "draw": d, "away_win": a}
    disagreement = _model_disagreement(probs, weights)

    # 第四阶段：特征层概率修正
    adjustment = apply_feature_adjustment(
        (h, d, a),
        matchup_features=matchup_features,
        feature_quality=feature_quality,
        max_shift=MAX_PROBABILITY_SHIFT,
    )
    h2 = adjustment["after_adjustment"]["home_win"]
    d2 = adjustment["after_adjustment"]["draw"]
    a2 = adjustment["after_adjustment"]["away_win"]

    # 修正后再次让模型分歧参与置信度评估
    confidence = _classify_confidence(
        home_match_count=home_match_count,
        away_match_count=away_match_count,
        recent_home=recent_home,
        recent_away=recent_away,
        disagreement=disagreement,
    )
    # 状态波动大 -> 置信度降一档（仅 medium -> low / high -> medium）
    if matchup_features:
        vol_gap = _safe_float(matchup_features.get("form_volatility_gap"))
        if vol_gap is not None and abs(vol_gap) > 1.5:
            if confidence == "high":
                confidence = "medium"
            elif confidence == "medium":
                confidence = "low"

    explanation = _chinese_explanation(
        home_team, away_team, h2, d2, a2,
        confidence=confidence, disagreement=disagreement,
    )
    notes: list[str] = []
    if dc_result.backend != "penaltyblog":
        notes.extend(dc_result.notes)
    if home_match_count < 20 or away_match_count < 20:
        notes.append("至少一支球队历史样本不足 20 场，置信度被降低。")
    if recent_home < 5 or recent_away < 5:
        notes.append("至少一支球队近 12 个月样本不足 5 场，置信度被降低。")
    if adjustment["adjustment_applied"]:
        notes.append(
            f"特征层小幅校准：主胜 {adjustment['before_adjustment']['home_win']:.2%}"
            f" → {h2:.2%}，最大幅度 6%。"
        )
    else:
        notes.append("特征层未做实质性概率调整。")
    return EnsembleResult(
        home_win=h2,
        draw=d2,
        away_win=a2,
        confidence=confidence,
        explanation=explanation,
        model_breakdown=probs,
        weights_used=weights,
        notes=notes,
        pre_adjustment=pre,
        adjustment_score=adjustment.get("adjustment_score"),
        adjustment_reason=adjustment.get("adjustment_reason", ""),
    )
