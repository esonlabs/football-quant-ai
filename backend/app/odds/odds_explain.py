"""赔率分析的中文解释生成 (Phase 6)。

所有解释必须经过 `app.utils.compliance_text.scrub` 检查，
确保不会出现 "稳赚 / 必中 / 包红" 等诱导性词汇。

解释模块生成三类输出：

1. `explain_signal` ：一段简短的价值信号描述。
2. `explain_kelly` ：Kelly 理论资金暴露说明。
3. `explain_overall`：综合解释（包含 EV、Edge、Kelly、风险）。
"""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

from ..utils import compliance_text

log = logging.getLogger(__name__)


SIGNAL_CN = {
    "no_signal": "暂无明显价值信号",
    "weak_signal": "弱信号",
    "moderate_signal": "中等信号",
    "strong_signal": "较强信号",
    "avoid": "建议回避分析",
}

OUTCOME_CN = {"H": "主胜", "D": "平局", "A": "客胜", "home": "主胜", "draw": "平局", "away": "客胜"}


def _fmt_pct(v: Optional[float], digits: int = 1) -> str:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "—"
    return f"{v * 100:.{digits}f}%"


def explain_signal(
    *,
    signal_level: str,
    best_outcome: Optional[str],
    reason: str,
) -> str:
    """Return a short Chinese description of the value signal."""
    cn_level = SIGNAL_CN.get(signal_level, "暂无明显价值信号")
    if best_outcome is None:
        body = (
            f"价值信号等级：{cn_level}。{reason}"
            "本结果仅为数据分析参考，不构成投注建议。"
        )
    else:
        outcome_cn = OUTCOME_CN.get(best_outcome, best_outcome)
        body = (
            f"价值信号等级：{cn_level}（{outcome_cn}）。{reason}"
            "本结果仅为数据分析参考，不构成投注建议。"
        )
    return compliance_text.scrub(body)


def explain_kelly(
    *,
    best_outcome: Optional[str],
    ev: Optional[float],
    capped_fraction: float,
    risk_level: str,
) -> str:
    """中文解释 Kelly 理论资金暴露参考。"""
    cn_outcome = OUTCOME_CN.get(best_outcome or "", "该赛果") if best_outcome else "该赛果"
    if ev is None or ev <= 0 or capped_fraction <= 0:
        return compliance_text.scrub(
            "当前 EV 不为正或模型置信度受限，Kelly 理论资金暴露为 0，"
            "不构成任何实操建议。"
        )
    return compliance_text.scrub(
        f"按当前模型概率与赔率，{cn_outcome} 方向的 Kelly 理论资金暴露为 "
        f"{capped_fraction * 100:.2f}%（风险等级：{risk_level}）。"
        f"Kelly 输出仅为理论资金暴露研究参考，不构成投注建议。"
    )


def explain_overall(
    *,
    model_probabilities: dict[str, Optional[float]],
    normalized_implied: dict[str, Optional[float]],
    ev_results: dict[str, dict[str, Any]],
    kelly_results: dict[str, dict[str, Any]],
    best_outcome: Optional[str],
    signal_level: str,
    warnings: list[str],
    disclaimer: str,
) -> str:
    """Build a long-form Chinese explanation combining all pieces."""
    pieces: list[str] = []
    pieces.append("**赔率价值分析说明**（仅作数据分析参考）\n")
    if best_outcome is not None:
        cn_outcome = OUTCOME_CN.get(best_outcome, best_outcome)
        p = model_probabilities.get({"H": "home", "D": "draw", "A": "away"}.get(best_outcome, ""))
        ip = normalized_implied.get({"H": "home", "D": "draw", "A": "away"}.get(best_outcome, ""))
        ev_block = ev_results.get({"H": "home", "D": "draw", "A": "away"}.get(best_outcome, "")) or {}
        edge = ev_block.get("edge")
        ev = ev_block.get("ev")
        kelly = kelly_results.get({"H": "home", "D": "draw", "A": "away"}.get(best_outcome, "")) or {}
        exposure = kelly.get("exposure_percent") or "0.00%"
        risk_level = kelly.get("risk_level") or "none"
        if p is not None and ip is not None:
            pieces.append(
                f"- 模型给出的 **{cn_outcome}** 概率为 {_fmt_pct(p, 1)}，"
                f"市场归一化隐含概率约为 {_fmt_pct(ip, 1)}，"
                f"两者差值约为 {_fmt_pct(edge, 2) if edge is not None else '—'} 个百分点。"
            )
        if ev is not None:
            pieces.append(
                f"- 按当前赔率计算，{cn_outcome} EV 约为 {ev * 100:.2f}%。"
            )
        if capped_fraction := kelly.get("capped_fraction"):
            if capped_fraction and capped_fraction > 0:
                pieces.append(
                    f"- 1/4 Kelly + 2% 上限后的理论资金暴露为 {exposure}（风险等级：{risk_level}）。"
                )
    else:
        pieces.append(
            "- 三个方向的 EV 均不为正，未识别出明显价值信号。"
        )
    if warnings:
        pieces.append("- 数据风险提示：")
        for w in warnings[:5]:
            pieces.append(f"  - {w}")
    pieces.append("\n" + disclaimer)
    text = "\n".join(pieces)
    return compliance_text.scrub(text)
