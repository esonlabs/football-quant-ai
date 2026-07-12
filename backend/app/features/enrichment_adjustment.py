"""第七阶段：增强数据概率修正 (Phase 7)。

接收 `enrichment_service` 的输出（伤停、阵容、xG、实时赔率），
对第六阶段集成后的概率做 **最多 4%** 的小幅修正。

约束（与 README 严格一致）：
- 第四阶段特征层最大修正 6%。
- 第七阶段增强数据最大额外修正 4%。
- 两者叠加最大 10%。
- 如果增强数据质量低，修正幅度按比例降低。
- 如果增强数据缺失，不做修正。
- 输出修正前 / 第四阶段修正后 / 第七阶段增强修正后三套概率。
- 所有解释都通过 compliance_text 过滤。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

from ..utils import compliance_text
from ..utils.probability import normalize_three

log = logging.getLogger(__name__)


MAX_ENHANCEMENT_SHIFT = 0.04
LOW_QUALITY_FACTOR = 0.4  # 数据质量偏低时再乘 0.4


def _safe_float(v: Any) -> Optional[float]:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def compute_enhancement_score(
    *,
    injury_impact_gap: Optional[float],
    lineup_completeness_gap: Optional[float],
    xg_gap: Optional[float],
    live_market_signal: Optional[float],
) -> Optional[float]:
    """Compute the raw enhancement signal in [-1, 1].

    We use signed features:
      - injury_impact_gap = away - home (positive ⇒ away worse ⇒ edge to home).
      - lineup_completeness_gap = home - away.
      - xg_gap = home - away (already away-negative-is-bad).
      - live_market_signal = home - away (markets lean home ⇒ positive).

    The score is a weighted sum bounded to [-1, 1].
    """
    parts: list[tuple[float, float]] = []
    if injury_impact_gap is not None:
        # Normalise by dividing by 6 (max plausible severity_score gap).
        v = max(-1.0, min(1.0, injury_impact_gap / 6.0))
        parts.append((0.30, v))
    if lineup_completeness_gap is not None:
        v = max(-1.0, min(1.0, lineup_completeness_gap))
        parts.append((0.20, v))
    if xg_gap is not None:
        # xg_gap is in expected goals per match; normalise by 1.5
        v = max(-1.0, min(1.0, xg_gap / 1.5))
        parts.append((0.30, v))
    if live_market_signal is not None:
        v = max(-1.0, min(1.0, live_market_signal))
        parts.append((0.20, v))
    if not parts:
        return None
    total_w = sum(w for w, _ in parts)
    score = sum(w * v for w, v in parts) / total_w
    return float(max(-1.0, min(1.0, score)))


def _live_market_signal(market: dict[str, Any]) -> Optional[float]:
    """Map market-average home / away probs to a signed signal.

    Returns home - away in [-1, 1]. Returns None if market is unavailable.
    """
    if not isinstance(market, dict):
        return None
    h = _safe_float(market.get("home_odds"))
    d = _safe_float(market.get("draw_odds"))
    a = _safe_float(market.get("away_odds"))
    if h is None or d is None or a is None:
        return None
    raw = (1.0 / h, 1.0 / d, 1.0 / a)
    s = sum(raw)
    if s <= 0:
        return None
    home_p = raw[0] / s
    away_p = raw[2] / s
    return float(max(-1.0, min(1.0, home_p - away_p)))


def apply_enrichment_adjustment(
    base_probs: tuple[float, float, float],
    *,
    injury_summary: Optional[dict[str, Any]] = None,
    lineup_summary: Optional[dict[str, Any]] = None,
    xg_summary: Optional[dict[str, Any]] = None,
    live_odds: Optional[dict[str, Any]] = None,
    max_shift: float = MAX_ENHANCEMENT_SHIFT,
) -> dict[str, Any]:
    """Apply the Phase 7 enhancement adjustment on top of the
    Phase 4 ensemble probabilities.

    Parameters
    ----------
    base_probs : (H, D, A)
        Probabilities from the Phase 4 ensemble (after feature
        adjustment). Will be re-normalised.
    injury_summary, lineup_summary, xg_summary, live_odds :
        Optional dicts produced by the enrichment services.

    Returns
    -------
    dict with `before`, `after`, `score`, `reason`, etc.
    """
    h, d, a = base_probs
    before = {"home_win": h, "draw": d, "away_win": a}

    inj_gap = (injury_summary or {}).get("injury_impact_gap")
    lineup_gap = (lineup_summary or {}).get("lineup_completeness_gap")
    xg_gap = (xg_summary or {}).get("xg_gap")
    market = (live_odds or {}).get("market_average") or {}
    live_sig = _live_market_signal(market)

    score = compute_enhancement_score(
        injury_impact_gap=inj_gap,
        lineup_completeness_gap=lineup_gap,
        xg_gap=xg_gap,
        live_market_signal=live_sig,
    )
    if score is None:
        return {
            "before": before,
            "after": before,
            "max_enhancement_probability_shift": max_shift,
            "adjustment_score": None,
            "adjustment_reason": compliance_text.scrub(
                "暂未获取到有效的增强数据，本次未做第七阶段修正。"
            ),
            "adjustment_applied": False,
        }

    # Quality attenuation: if lineup / xg are unavailable, lower the
    # shift magnitude.
    quality_factor = 1.0
    missing_signals: list[str] = []
    if lineup_gap is None:
        quality_factor *= 0.85
        missing_signals.append("lineup")
    if xg_gap is None:
        quality_factor *= 0.85
        missing_signals.append("xg")
    if live_sig is None:
        quality_factor *= 0.9
        missing_signals.append("live_odds")
    if inj_gap is None:
        quality_factor *= 0.7
        missing_signals.append("injuries")

    shift = score * max_shift * quality_factor
    if abs(shift) < 1e-5:
        shift = 0.0
    h2 = h + shift
    a2 = a - shift
    h2, d, a2 = normalize_three(h2, d, a2)
    after = {"home_win": h2, "draw": d, "away_win": a2}

    direction_cn = (
        "主胜" if shift > 0 else "客胜" if shift < 0 else "未调整"
    )
    reason_bits: list[str] = []
    if inj_gap is not None and abs(inj_gap) >= 1.0:
        which = "客队" if inj_gap > 0 else "主队"
        reason_bits.append(f"{which}伤停影响较大（差距 {inj_gap:.1f}）")
    if xg_gap is not None and abs(xg_gap) >= 0.3:
        which = "主队" if xg_gap > 0 else "客队"
        reason_bits.append(f"{which}近期 xG 略占优（差距 {xg_gap:.2f}）")
    if live_sig is not None and abs(live_sig) >= 0.05:
        which = "主队" if live_sig > 0 else "客队"
        reason_bits.append(f"实时市场概率倾向{which}")
    if not reason_bits:
        reason_bits.append("增强数据信号整体均衡")
    if missing_signals:
        reason_bits.append(
            "以下增强组暂未获取：" + "、".join(missing_signals)
        )
    reason_text = (
        f"增强数据 {direction_cn}方向信号 score={score:.3f}，"
        + "；".join(reason_bits)
        + f"。最大增强修正 {max_shift:.0%}，实际 capped = {abs(shift):.4%}（{shift * 100:.2f}%）。"
        "本结果仅为数据分析参考，不构成投注建议。"
    )
    return {
        "before": before,
        "after": after,
        "max_enhancement_probability_shift": max_shift,
        "adjustment_score": round(score, 4),
        "adjustment_reason": compliance_text.scrub(reason_text),
        "adjustment_applied": abs(shift) > 0.0005,
        "quality_factor": round(quality_factor, 3),
    }
