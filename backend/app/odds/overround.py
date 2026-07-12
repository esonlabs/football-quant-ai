"""市场水位 (overround / vig / margin) 计算 (Phase 6)。

胜平负三项赔率隐含的"原始"概率之和天然大于 1（因为博彩公司
要抽取利润）。这个超出 1 的部分就是 overround。

- overround = sum(1/odds_i) - 1
- 归一化概率 = (1/odds_i) / sum(1/odds_j)

注意：

- 单项赔率缺失时，我们不强行用 0 填充；该项会从 overround
  计算中**省略**（这意味着剩余项的隐含概率归一化和原始计算
  会有偏差，我们用 partial 标记这种情况）。
- overround <= 0 视为异常市场（可能是数据错误或极端低水）。
- overround > 0.12 视为高水位（盈利空间被市场严重抽水）。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

log = logging.getLogger(__name__)


# 阈值常量（与 spec 对齐）
HIGH_MARGIN_THRESHOLD = 0.12
LOW_MARGIN_THRESHOLD = 0.02  # < 2% 通常是低水（比如亚盘换算后的 Pinnacle）


def calculate_overround(
    home_odds: Optional[float],
    draw_odds: Optional[float],
    away_odds: Optional[float],
) -> dict[str, Any]:
    """根据三项赔率计算 overround。

    返回结构：

    {
        "overround": float | None,
        "market_margin_percent": str | None,
        "status": "ok" | "partial" | "abnormal" | "high_margin",
        "available_outcomes": list[str],
        "missing_outcomes": list[str],
    }
    """
    odds = {"home": home_odds, "draw": draw_odds, "away": away_odds}
    available: dict[str, float] = {}
    missing: list[str] = []
    for k, v in odds.items():
        if v is None:
            missing.append(k)
        else:
            try:
                f = float(v)
            except (TypeError, ValueError):
                missing.append(k)
                continue
            if math.isnan(f) or math.isinf(f) or f < 1.01:
                missing.append(k)
                continue
            available[k] = f
    if not available:
        return {
            "overround": None,
            "market_margin_percent": None,
            "status": "abnormal",
            "available_outcomes": [],
            "missing_outcomes": list(missing),
        }
    raw_sum = sum(1.0 / v for v in available.values())
    overround = raw_sum - 1.0
    if overround <= 0:
        status = "abnormal"
    elif overround > HIGH_MARGIN_THRESHOLD:
        status = "high_margin"
    elif overround < LOW_MARGIN_THRESHOLD:
        # 低水不视为异常，但提示这是低水
        status = "ok"
    else:
        status = "ok"
    if missing:
        # 只用了部分结果计算，标记 partial
        if status == "ok":
            status = "partial"
    return {
        "overround": float(overround),
        "market_margin_percent": f"{overround * 100:.2f}%",
        "status": status,
        "available_outcomes": list(available.keys()),
        "missing_outcomes": list(missing),
    }


def normalize_probabilities(
    home_odds: Optional[float],
    draw_odds: Optional[float],
    away_odds: Optional[float],
) -> dict[str, Optional[float]]:
    """把三项赔率换算成归一化后的隐含概率（仅对存在的项做归一化）。

    归一化基数 = 该项的原始隐含概率之和（即"部分 overround"）。
    当某项缺失时，对应字段返回 None。
    """
    odds = {"home": home_odds, "draw": draw_odds, "away": away_odds}
    raw: dict[str, Optional[float]] = {}
    for k, v in odds.items():
        if v is None:
            raw[k] = None
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            raw[k] = None
            continue
        if math.isnan(f) or math.isinf(f) or f < 1.01:
            raw[k] = None
            continue
        raw[k] = 1.0 / f
    raw_sum = sum(p for p in raw.values() if p is not None)
    if raw_sum <= 0:
        return {"home": None, "draw": None, "away": None}
    return {k: (p / raw_sum if p is not None else None) for k, p in raw.items()}


def is_high_margin(overround: Optional[float]) -> bool:
    """Quick helper used by the value detector."""
    if overround is None:
        return False
    return float(overround) > HIGH_MARGIN_THRESHOLD
