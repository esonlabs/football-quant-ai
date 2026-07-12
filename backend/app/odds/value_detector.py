"""价值信号识别 (Phase 6)。

输入：模型概率、归一化隐含概率、EV、Kelly、置信度、特征质量、
overround、历史回测表现。**只**输出"价值信号"标签，**绝不**
输出"投注推荐"或"必中"等任何诱导文案。

信号等级（与 spec 对齐）：
- no_signal       ：EV <= 0
- weak_signal     ：EV > 0 但 confidence low 或 edge < 0.03
- moderate_signal ：EV > 0, edge >= 0.03, confidence medium/high, overround <= 0.08
- strong_signal   ：EV >= 0.05, edge >= 0.05, confidence high, overround <= 0.06
- avoid           ：overround > 0.12，或置信度 low 且样本量不足

注意：这里的"避免"指的是"数据风险高，回避分析"，不是"投注建议"。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from . import ev_calculator, kelly

log = logging.getLogger(__name__)


HIGH_MARGIN_THRESHOLD = 0.12
MODERATE_OVERROUND = 0.08
STRONG_OVERROUND = 0.06
MODERATE_EDGE = 0.03
STRONG_EDGE = 0.05
STRONG_EV = 0.05


def detect_value_signal(
    *,
    model_probabilities: dict[str, Optional[float]],
    market_odds: dict[str, Optional[float]],
    normalized_implied: dict[str, Optional[float]],
    confidence: Optional[str] = None,
    feature_quality: Optional[dict[str, Any]] = None,
    backtest_log_loss: Optional[float] = None,
    sample_size: int = 0,
    overround: Optional[float] = None,
) -> dict[str, Any]:
    """综合判断"价值信号"等级。

    返回结构：
        {
            "best_value_outcome": "H" | "D" | "A" | None,
            "signal_level": "no_signal" | ...,
            "reason": "...",
            "warnings": [...],
        }
    """
    warnings: list[str] = []
    # 1) 计算 EV
    ev_results = ev_calculator.calculate_all_ev(
        model_probabilities, market_odds, normalized_implied,
    )
    best = ev_calculator.best_positive_outcome(ev_results)
    best_ev = (
        (ev_results.get({"H": "home", "D": "draw", "A": "away"}.get(best or "", "")) or {}).get("ev")
        if best else None
    )
    best_block = (
        ev_results.get({"H": "home", "D": "draw", "A": "away"}.get(best or "")) or {}
        if best else {}
    )
    best_edge = best_block.get("edge")
    # 2) 计算 Kelly（用于评估理论资金暴露）
    kelly_results = kelly.calculate_all_kelly(
        model_probabilities, market_odds, ev_results,
        overround=overround, confidence=confidence,
    )
    # 3) 数据基础警告
    if not feature_quality:
        feature_quality = {}
    has_xg = bool(feature_quality.get("has_xg"))
    has_injuries = bool(feature_quality.get("has_injuries"))
    has_lineups = bool(feature_quality.get("has_lineups"))
    if not has_xg:
        warnings.append("免费数据源缺少 xG（预期进球）信息。")
    if not has_injuries:
        warnings.append("免费数据源缺少伤停信息。")
    if not has_lineups:
        warnings.append("免费数据源缺少首发阵容信息。")
    if sample_size and sample_size < 30:
        warnings.append("球队历史样本不足 30 场，信号可靠性下降。")
    if backtest_log_loss is not None and backtest_log_loss > 1.05:
        warnings.append("历史回测 Log Loss 偏高，模型概率质量一般。")
    warnings.append("历史回测结果不代表未来表现。")
    # 4) 优先级 1：避免
    if overround is not None and overround > HIGH_MARGIN_THRESHOLD:
        return _build(
            best, "avoid",
            f"市场水位偏高（{overround * 100:.1f}% > 12%），市场抽水严重，回避分析。",
            warnings,
        )
    if confidence == "low" and sample_size < 30:
        return _build(
            best, "avoid",
            "模型置信度为 low 且样本量不足，信号可靠性低，回避分析。",
            warnings,
        )
    # 5) 优先级 2：无信号
    if best is None or (best_ev is not None and best_ev <= 0):
        return _build(
            best, "no_signal",
            "三个方向的 EV 均不为正，未识别出明显价值信号。",
            warnings,
        )
    # 6) 强信号
    if (
        best_ev is not None and best_ev >= STRONG_EV
        and best_edge is not None and best_edge >= STRONG_EDGE
        and confidence == "high"
        and (overround is None or overround <= STRONG_OVERROUND)
    ):
        return _build(
            best, "strong_signal",
            _strong_reason(best, best_ev, best_edge, overround),
            warnings,
        )
    # 7) 中等信号
    if (
        best_ev is not None and best_ev > 0
        and best_edge is not None and best_edge >= MODERATE_EDGE
        and confidence in ("medium", "high")
        and (overround is None or overround <= MODERATE_OVERROUND)
    ):
        return _build(
            best, "moderate_signal",
            _moderate_reason(best, best_ev, best_edge, overround),
            warnings,
        )
    # 8) 弱信号
    if best_ev is not None and best_ev > 0 and (best_edge is None or best_edge > 0):
        reason = (
            f"模型{_outcome_cn(best)}概率高于市场归一化隐含概率，"
            f"EV 约 {best_ev * 100:.2f}%。但当前置信度为 "
            f"{confidence or 'unknown'}，edge 仅 "
            f"{'%.2f' % (best_edge * 100) if best_edge is not None else '—'}%，"
            f"信号强度有限，仅作为数据研究参考。"
        )
        return _build(best, "weak_signal", reason, warnings)
    # 兜底
    return _build(
        best, "no_signal",
        "未识别出明显价值信号。",
        warnings,
    )


def _build(
    best: Optional[str],
    level: str,
    reason: str,
    warnings: list[str],
) -> dict[str, Any]:
    return {
        "best_value_outcome": best,
        "signal_level": level,
        "reason": reason,
        "warnings": warnings,
    }


def _outcome_cn(letter: Optional[str]) -> str:
    return {"H": "主胜", "D": "平局", "A": "客胜"}.get(letter or "", "该赛果")


def _strong_reason(best: str, ev: float, edge: float, overround: Optional[float]) -> str:
    ov = f"，市场水位约 {overround * 100:.1f}%" if overround is not None else ""
    return (
        f"模型{_outcome_cn(best)}概率高于市场归一化隐含概率约 {edge * 100:.2f} 个百分点，"
        f"EV 约 {ev * 100:.2f}%，置信度高{ov}，"
        f"满足较强价值信号的多项条件。但该结论仍受限于免费数据源，"
        f"仅作为数据研究参考，不构成投注建议。"
    )


def _moderate_reason(best: str, ev: float, edge: float, overround: Optional[float]) -> str:
    ov = f"，市场水位约 {overround * 100:.1f}%" if overround is not None else ""
    return (
        f"模型{_outcome_cn(best)}概率高于市场归一化隐含概率约 {edge * 100:.2f} 个百分点，"
        f"EV 约 {ev * 100:.2f}%，置信度 medium 或 high{ov}。"
        f"信号强度中等，仅作为数据研究参考。"
    )
