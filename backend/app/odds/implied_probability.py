"""市场隐含概率 (implied probability) (Phase 6)。

更倾向于使用 overround.py 的工具计算，但保留本模块以兼容
spec 中提到的 `raw_implied` / `normalized_implied` 字段命名，
并向上层提供统一的"隐含概率 dict"接口。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

from . import odds_converter, overround

log = logging.getLogger(__name__)


def raw_implied(home_odds: Optional[float],
                draw_odds: Optional[float],
                away_odds: Optional[float]) -> dict[str, Optional[float]]:
    """返回 {home, draw, away} 的原始（未归一化）隐含概率。"""
    return {
        "home": odds_converter.decimal_to_probability(home_odds),
        "draw": odds_converter.decimal_to_probability(draw_odds),
        "away": odds_converter.decimal_to_probability(away_odds),
    }


def normalized_implied(home_odds: Optional[float],
                       draw_odds: Optional[float],
                       away_odds: Optional[float]) -> dict[str, Optional[float]]:
    """返回 {home, draw, away} 的归一化隐含概率。

    本质上是 `overround.normalize_probabilities` 的别名。
    """
    return overround.normalize_probabilities(home_odds, draw_odds, away_odds)


def full_implied(home_odds: Optional[float],
                 draw_odds: Optional[float],
                 away_odds: Optional[float]) -> dict[str, Any]:
    """组合结构：raw + normalized + overround + status。"""
    raw = raw_implied(home_odds, draw_odds, away_odds)
    norm = normalized_implied(home_odds, draw_odds, away_odds)
    ov = overround.calculate_overround(home_odds, draw_odds, away_odds)
    return {
        "raw": raw,
        "normalized": norm,
        "overround": ov["overround"],
        "market_margin": ov["market_margin_percent"],
        "overround_status": ov["status"],
        "available_outcomes": ov["available_outcomes"],
        "missing_outcomes": ov["missing_outcomes"],
    }
