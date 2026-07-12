"""赔率风险评估 (Phase 6)。

判断：

- 数据完整性：哪些字段缺失、哪些赔率不可用。
- 异常水位：overround 异常高 / 异常低。
- 异常赔率：单项赔率远低于 1.01（无效）或极端高（> 50）。

返回结构化 warning 列表 + 一段"风险等级"描述。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

log = logging.getLogger(__name__)


# 阈值（与 spec 对齐）
HIGH_MARGIN = 0.12
LOW_MARGIN = 0.005
EXTREME_ODDS = 50.0  # 任何 > 50 的十进制赔率视为"长尾极端"


def assess_risk(
    *,
    home_odds: Optional[float],
    draw_odds: Optional[float],
    away_odds: Optional[float],
    overround: Optional[float],
    missing_fields: list[str],
    confidence: Optional[str] = None,
    sample_size: int = 0,
) -> dict[str, Any]:
    """评估赔率数据本身的风险。

    返回结构：
        {
            "risk_level": "low" | "medium" | "high" | "extreme",
            "warnings": [str, ...],
            "missing_fields": [str, ...],
            "overround_status": "ok" | "abnormal" | "high_margin" | "low_margin",
        }
    """
    warnings: list[str] = []
    risk_level = "low"

    if missing_fields:
        warnings.append(f"以下赔率字段缺失或不可用：{', '.join(missing_fields)}。")
        risk_level = "high"

    # 极端赔率
    for label, v in (("home", home_odds), ("draw", draw_odds), ("away", away_odds)):
        if v is None:
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            warnings.append(f"{label} 赔率无法解析。")
            risk_level = _bump(risk_level, "high")
            continue
        if math.isnan(fv) or math.isinf(fv):
            warnings.append(f"{label} 赔率为非法值。")
            risk_level = _bump(risk_level, "high")
            continue
        if fv < 1.01:
            warnings.append(f"{label} 赔率 {fv} 过低，疑似数据异常。")
            risk_level = _bump(risk_level, "high")
        elif fv > EXTREME_ODDS:
            warnings.append(f"{label} 赔率 {fv} 极端高，长尾事件概率极低。")
            risk_level = _bump(risk_level, "medium")

    # 水位
    if overround is None:
        warnings.append("overround 不可计算（赔率缺失）。")
        overround_status = "abnormal"
        risk_level = _bump(risk_level, "medium")
    else:
        if overround <= 0:
            warnings.append(f"overround = {overround:.4f}，异常低（可能为数据错误或样本偏差）。")
            overround_status = "abnormal"
            risk_level = _bump(risk_level, "high")
        elif overround > HIGH_MARGIN:
            warnings.append(
                f"市场水位偏高（{overround * 100:.2f}% > {HIGH_MARGIN * 100:.0f}%），"
                f"市场抽水严重，分析价值降低。"
            )
            overround_status = "high_margin"
            risk_level = _bump(risk_level, "high")
        elif overround < LOW_MARGIN:
            warnings.append(
                f"市场水位偏低（{overround * 100:.2f}%），可能是 Pinnacle 等低水盘口。"
            )
            overround_status = "low_margin"
        else:
            overround_status = "ok"

    # 置信度
    if confidence == "low":
        warnings.append("模型置信度为 low，建议结合更多数据综合判断。")
        risk_level = _bump(risk_level, "medium")
    # 样本量
    if sample_size and sample_size < 30:
        warnings.append("球队历史样本不足 30 场，信号可靠性下降。")
        risk_level = _bump(risk_level, "medium")

    return {
        "risk_level": risk_level,
        "warnings": warnings,
        "missing_fields": missing_fields,
        "overround_status": overround_status,
    }


def _bump(current: str, target: str) -> str:
    order = {"low": 0, "medium": 1, "high": 2, "extreme": 3}
    if order.get(target, 0) > order.get(current, 0):
        return target
    return current
