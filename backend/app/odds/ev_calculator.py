"""EV 期望值计算 (Phase 6)。

核心公式：
    EV = model_probability * decimal_odds - 1

含义：每押 1 单位，理论上长期平均能拿回 EV。
- EV > 0：长期理论正收益
- EV = 0：长期理论打平
- EV < 0：长期理论亏损

我们还提供：
- edge = model_probability - normalized_implied_probability
  （模型与市场对同一赛果的概率估计差）
- is_positive_ev = (ev > 0)
- 弱信号标记：模型置信度 low 时，即使 EV > 0，也只能算
  weak_signal（不在本模块内处理，由 value_detector 决策）。
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, Optional

log = logging.getLogger(__name__)


@dataclass
class EVPerOutcome:
    outcome: str           # "home" / "draw" / "away"
    model_probability: Optional[float]
    market_odds: Optional[float]
    implied_probability: Optional[float]  # 归一化后的市场隐含概率
    edge: Optional[float]
    ev: Optional[float]
    is_positive_ev: bool
    note: str = ""


def calculate_ev(
    model_probability: Optional[float],
    decimal_odds: Optional[float],
    *,
    implied_probability: Optional[float] = None,
) -> dict[str, Any]:
    """计算单项赛果的 EV。

    `model_probability` 必须在 [0, 1] 区间。
    `decimal_odds` 必须 > 1.0。
    `implied_probability` 缺省时无法计算 edge，会被记为 None。
    """
    if model_probability is None or decimal_odds is None:
        return {
            "edge": None,
            "ev": None,
            "is_positive_ev": False,
            "note": "缺少模型概率或赔率，无法计算 EV。",
        }
    p = float(model_probability)
    o = float(decimal_odds)
    if math.isnan(p) or math.isnan(o) or math.isinf(p) or math.isinf(o):
        return {
            "edge": None,
            "ev": None,
            "is_positive_ev": False,
            "note": "模型概率或赔率非法。",
        }
    if p < 0 or p > 1:
        return {
            "edge": None,
            "ev": None,
            "is_positive_ev": False,
            "note": "模型概率超出 [0, 1] 区间。",
        }
    if o <= 1.0:
        return {
            "edge": None,
            "ev": None,
            "is_positive_ev": False,
            "note": "赔率必须 > 1.0。",
        }
    ev = p * o - 1.0
    edge: Optional[float] = None
    if implied_probability is not None:
        try:
            ip = float(implied_probability)
            if not (math.isnan(ip) or math.isinf(ip)):
                edge = p - ip
        except (TypeError, ValueError):
            edge = None
    return {
        "edge": edge,
        "ev": float(ev),
        "is_positive_ev": bool(ev > 0),
        "note": "",
    }


def calculate_all_ev(
    model_probabilities: dict[str, Optional[float]],
    market_odds: dict[str, Optional[float]],
    normalized_implied: dict[str, Optional[float]],
) -> dict[str, dict[str, Any]]:
    """同时计算 home/draw/away 的 EV。

    返回 {outcome: {edge, ev, is_positive_ev, note}}。模型概率
    或赔率缺失时该 outcome 的所有字段均为 None / False。
    """
    out: dict[str, dict[str, Any]] = {}
    for outcome in ("home", "draw", "away"):
        p = model_probabilities.get(outcome)
        o = market_odds.get(outcome)
        ip = normalized_implied.get(outcome)
        if p is None or o is None:
            out[outcome] = {
                "edge": None,
                "ev": None,
                "is_positive_ev": False,
                "note": "缺少模型概率或赔率。",
            }
            continue
        out[outcome] = calculate_ev(p, o, implied_probability=ip)
    return out


def best_positive_outcome(
    ev_results: dict[str, dict[str, Any]],
) -> Optional[str]:
    """在所有 EV > 0 的 outcome 中选 EV 最大的那个。返回 'H' / 'D' / 'A' / None。"""
    best_label: Optional[str] = None
    best_ev: Optional[float] = None
    label_map = {"home": "H", "draw": "D", "away": "A"}
    for outcome, res in ev_results.items():
        ev = res.get("ev")
        if ev is None:
            continue
        if ev <= 0:
            continue
        if best_ev is None or ev > best_ev:
            best_ev = ev
            best_label = label_map.get(outcome, outcome)
    return best_label
