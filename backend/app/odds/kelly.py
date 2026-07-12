"""Kelly 资金管理 (Phase 6)。

标准 Kelly 公式（十进制赔率版本）：
    f* = (b * p - q) / b
    其中 b = decimal_odds - 1, p = model_probability, q = 1 - p

本系统**只**输出**理论资金暴露参考**：

- 使用 1/4 Kelly (`kelly_multiplier = 0.25`) 起步，避免
  在概率估计不准确时过度暴露。
- 全局最大资金暴露 (`max_exposure = 0.02`)：即使 Kelly 算
  出来更高，最终暴露也不超过 2%。
- 模型置信度 low 时，进一步衰减（最低降到 0）。
- 市场水位（overround）过高时，进一步衰减。
- EV <= 0 时直接为 0。

风险等级映射：
- EV <= 0                         → none
- EV > 0 且 confidence = low      → avoid
- exposure <= 0.005               → low
- exposure <= 0.01                → medium
- exposure <= 0.02                → high
- overround > 0.12                → avoid
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Optional

log = logging.getLogger(__name__)


# 默认参数（与 spec 对齐）
DEFAULT_KELLY_MULTIPLIER = 0.25
DEFAULT_MAX_EXPOSURE = 0.02
LOW_MARGIN_OVERROUND = 0.12  # 超过此值视为高水位，进一步降级


@dataclass
class KellyPerOutcome:
    outcome: str
    raw_kelly: float
    fractional_kelly: float
    capped_fraction: float
    exposure_percent: str
    risk_level: str
    note: str


# ---------------------------------------------------------------------------
# Core calculations
# ---------------------------------------------------------------------------
def _raw_kelly(model_probability: Optional[float], decimal_odds: Optional[float]) -> Optional[float]:
    """Return the un-capped Kelly fraction, or None on bad input."""
    if model_probability is None or decimal_odds is None:
        return None
    p = float(model_probability)
    o = float(decimal_odds)
    if math.isnan(p) or math.isnan(o) or math.isinf(p) or math.isinf(o):
        return None
    if p <= 0 or p >= 1:
        return None
    if o <= 1.0:
        return None
    b = o - 1.0
    q = 1.0 - p
    k = (b * p - q) / b
    return float(k)


def classify_risk_level(
    *,
    capped_fraction: float,
    ev: Optional[float],
    overround: Optional[float],
    confidence: Optional[str],
) -> str:
    """Map a (fraction, EV, overround, confidence) tuple to a risk level."""
    if ev is None or ev <= 0:
        return "none"
    if overround is not None and overround > LOW_MARGIN_OVERROUND:
        return "avoid"
    if confidence == "low":
        return "avoid"
    if capped_fraction <= 0:
        return "none"
    if capped_fraction <= 0.005:
        return "low"
    if capped_fraction <= 0.01:
        return "medium"
    if capped_fraction <= 0.02:
        return "high"
    # 超过 2% 的部分被 cap 掉，分类仍按 cap 后
    return "high"


def calculate_kelly(
    model_probability: Optional[float],
    decimal_odds: Optional[float],
    *,
    ev: Optional[float] = None,
    overround: Optional[float] = None,
    confidence: Optional[str] = None,
    kelly_multiplier: float = DEFAULT_KELLY_MULTIPLIER,
    max_exposure: float = DEFAULT_MAX_EXPOSURE,
) -> dict[str, Any]:
    """为单项赛果计算理论 Kelly 资金暴露参考。

    返回结构（同时落到 dict + dataclass 风格）：
        {
            "raw_kelly": float,
            "fractional_kelly": float,
            "capped_fraction": float,
            "exposure_percent": "0.66%",
            "risk_level": "low",
            "note": "..."
        }
    """
    note_parts: list[str] = []
    # 1) 防御性输入处理
    if ev is not None and ev <= 0:
        return _zero_kelly("EV 不为正，不产生理论资金暴露。")
    raw = _raw_kelly(model_probability, decimal_odds)
    if raw is None or raw <= 0:
        return _zero_kelly("模型概率或赔率不足以支撑正 Kelly。")
    # 2) 分数 Kelly
    mult = max(0.01, min(1.0, float(kelly_multiplier)))
    fractional = raw * mult
    note_parts.append(f"采用 {mult:g} × 分数 Kelly 起步。")
    # 3) 置信度衰减
    if confidence == "low":
        # 进一步降为 0
        return _zero_kelly("模型置信度为 low，理论资金暴露归零。")
    # 4) 高水位衰减
    if overround is not None and overround > LOW_MARGIN_OVERROUND:
        # 高水位时再乘以 0.5
        fractional *= 0.5
        note_parts.append(f"市场水位偏高（> {LOW_MARGIN_OVERROUND:.0%}），进一步衰减 50%。")
    # 5) 暴露上限
    cap = max(0.001, float(max_exposure))
    capped = min(fractional, cap)
    note_parts.append(
        f"最大理论暴露 {cap:.1%}，"
        f"实际 capped = {capped:.4%}（{capped * 100:.2f}%）。"
    )
    risk = classify_risk_level(
        capped_fraction=capped,
        ev=ev if ev is not None else 0.0,
        overround=overround,
        confidence=confidence,
    )
    return {
        "raw_kelly": float(raw),
        "fractional_kelly": float(fractional),
        "capped_fraction": float(capped),
        "exposure_percent": f"{capped * 100:.2f}%",
        "risk_level": risk,
        "note": "".join(note_parts) if note_parts else "理论 Kelly 资金暴露参考。",
    }


def calculate_all_kelly(
    model_probabilities: dict[str, Optional[float]],
    market_odds: dict[str, Optional[float]],
    ev_results: dict[str, dict[str, Any]],
    *,
    overround: Optional[float] = None,
    confidence: Optional[str] = None,
    kelly_multiplier: float = DEFAULT_KELLY_MULTIPLIER,
    max_exposure: float = DEFAULT_MAX_EXPOSURE,
) -> dict[str, dict[str, Any]]:
    """同时计算 home/draw/away 的 Kelly。"""
    out: dict[str, dict[str, Any]] = {}
    for outcome in ("home", "draw", "away"):
        p = model_probabilities.get(outcome)
        o = market_odds.get(outcome)
        ev_block = ev_results.get(outcome) or {}
        ev_val = ev_block.get("ev")
        out[outcome] = calculate_kelly(
            p,
            o,
            ev=ev_val,
            overround=overround,
            confidence=confidence,
            kelly_multiplier=kelly_multiplier,
            max_exposure=max_exposure,
        )
    return out


def _zero_kelly(note: str) -> dict[str, Any]:
    return {
        "raw_kelly": 0.0,
        "fractional_kelly": 0.0,
        "capped_fraction": 0.0,
        "exposure_percent": "0.00%",
        "risk_level": "none",
        "note": note,
    }
