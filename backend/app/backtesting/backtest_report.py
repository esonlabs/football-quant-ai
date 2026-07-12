"""Markdown report generation for the Phase 5 backtest system.

Given a fully populated `BacktestRunResult` (predictions + metrics
+ comparisons + calibrations) we render a single Markdown file
under `data/processed/backtest_report.md`. The report is intentionally
in Chinese (the rest of the project is bilingual but the report
itself is the canonical user-facing artefact) and always ends with
a "风险与限制" section that makes the disclaimer explicit.

The function is pure: it takes a result, returns a Markdown string,
and only writes to disk when the caller asks for it. This makes it
trivially testable.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from . import backtest_metrics as bm
from .backtest_runner import BacktestRunResult

log = logging.getLogger(__name__)


DEFAULT_REPORT_PATH = "data/processed/backtest_report.md"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def _fmt_pct(x: Optional[float], digits: int = 1) -> str:
    if x is None:
        return "—"
    return f"{100.0 * x:.{digits}f}%"


def _fmt_float(x: Optional[float], digits: int = 3) -> str:
    if x is None:
        return "—"
    if x != x:  # NaN
        return "—"
    return f"{x:.{digits}f}"


def _model_cn(name: str) -> str:
    return {
        "elo": "Elo",
        "poisson": "Poisson",
        "dixon_coles": "Dixon-Coles",
        "ensemble": "Ensemble",
        "adaptive_ensemble": "Adaptive Ensemble",
        "feature_adjusted_ensemble": "Legacy FAE",
    }.get(name, name)


def _finding_for_outcome(metrics: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    if metrics.get("home_win_hit_rate") is not None and metrics.get("draw_hit_rate") is not None:
        if metrics["draw_hit_rate"] < 0.30 and metrics.get("draw_count", 0) >= 30:
            findings.append(
                "模型对主胜的识别能力明显高于平局。平局样本的命中率较低，"
                "这是足球胜平负预测中的常见难点，胜平负中平局是低概率事件且充满随机性。"
            )
    return findings


def _finding_for_calibration(metrics: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    gap = metrics.get("overconfidence_gap")
    if gap is None:
        return findings
    if gap > 0.03:
        findings.append(
            f"模型在历史回测中平均置信度高出实际命中率约 {gap:.1%}，"
            "存在轻微过度自信，建议通过概率校准进行修正。"
        )
    elif gap < -0.03:
        findings.append(
            f"模型在历史回测中平均置信度低于实际命中率约 {abs(gap):.1%}，"
            "略偏保守，可考虑结合盘口赔率进行微调。"
        )
    return findings


def _finding_for_log_loss(metrics: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    ll = metrics.get("log_loss")
    if ll is None:
        return findings
    if ll < 0.95:
        findings.append(
            f"Log Loss = {ll:.3f}，三向概率整体校准良好。"
            "足球比赛随机性较大，Log Loss 通常很难低于 0.95，"
            "本回测表现属于可参考区间。"
        )
    elif ll < 1.05:
        findings.append(
            f"Log Loss = {ll:.3f}，三向概率处于常见范围，"
            "具备一定区分能力。"
        )
    else:
        findings.append(
            f"Log Loss = {ll:.3f}，三向概率质量一般，"
            "可结合盘口或 xG 数据进一步改进。"
        )
    return findings


# ---------------------------------------------------------------------------
# Top-level render
# ---------------------------------------------------------------------------
def render_report(
    result: BacktestRunResult,
    *,
    calibration: Optional[dict[str, Any]] = None,
) -> str:
    """Return a Markdown string summarising `result`.

    `calibration` is a flat dict with `before` / `after` / `note`
    for one (or all) models — kept as an optional argument for
    backward compatibility with the older single-model CLI.
    """
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    md: list[str] = []
    md.append("# Football Quant AI 回测报告")
    md.append("")
    md.append("> 本报告展示 Football Quant AI 在历史已结束比赛上的回测表现。"
              "回测过程中，**每一场比赛的预测只能使用该比赛日期之前的数据**，"
              "不存在未来数据泄漏。")
    md.append("")
    # 1. 范围
    md.append("## 1. 回测范围")
    md.append("")
    md.append("| 项目 | 值 |")
    md.append("| --- | --- |")
    md.append(f"| 联赛 | {result.competition} |")
    md.append(f"| 赛季范围 | {result.season_start} – {result.season_end} |")
    md.append(f"| 候选比赛数 | {result.total_candidate_matches} |")
    md.append(f"| 实际测试数 | {result.tested_matches // max(len(result.models), 1)}（按模型单场计数）|")
    md.append(f"| 跳过比赛数 | {result.skipped_matches // max(len(result.models), 1)}（赛前样本不足）|")
    md.append(f"| 最小训练样本数 | {result.min_training_matches} |")
    md.append(f"| 模型 | {', '.join(_model_cn(m) for m in result.models)} |")
    md.append(f"| 校准方法 | {result.calibration_method} |")
    md.append(f"| 数据源 | Football Quant AI SQLite 数据库（football-data.co.uk 等）|")
    md.append(f"| 生成时间 | {now} |")
    md.append("")
    # 2. 总体表现
    md.append("## 2. 总体表现")
    md.append("")
    md.append("| 指标 | 数值 | 说明 |")
    md.append("| --- | --- | --- |")
    if result.metrics_per_model:
        # Use adaptive / ensemble as headline.
        for prefer in ("adaptive_ensemble", "ensemble"):
            if prefer in result.metrics_per_model:
                headline = result.metrics_per_model[prefer]
                headline_name = _model_cn(prefer)
                break
        else:
            any_name = next(iter(result.metrics_per_model))
            headline = result.metrics_per_model[any_name]
            headline_name = _model_cn(any_name)
        md.append(f"| Accuracy | {_fmt_pct(headline.get('accuracy'))} | 最高概率结果命中率（{headline_name}）|")
        md.append(f"| Log Loss | {_fmt_float(headline.get('log_loss'))} | 越低越好 |")
        md.append(f"| Brier Score | {_fmt_float(headline.get('brier_score'))} | 越低越好 |")
        md.append(f"| ECE | {_fmt_float(headline.get('expected_calibration_error'))} | 期望校准误差，越低越好 |")
        md.append(f"| MCE | {_fmt_float(headline.get('maximum_calibration_error'))} | 最大校准误差，越低越好 |")
        md.append(f"| RPS | {_fmt_float(headline.get('ranked_probability_score'))} | 排名概率得分 |")
    else:
        md.append("| Accuracy | — | 没有可用回测数据 |")
    md.append("")
    # 3. 主胜 / 平局 / 客胜
    md.append("## 3. 主胜 / 平局 / 客胜表现")
    md.append("")
    if result.metrics_per_model:
        md.append("| 赛果类型 | 样本数 | 命中率 | 平均预测概率 |")
        md.append("| --- | --- | --- | --- |")
        headline_name = None
        for prefer in ("adaptive_ensemble", "ensemble"):
            if prefer in result.metrics_per_model:
                headline_name = prefer
                break
        if headline_name is None:
            headline_name = next(iter(result.metrics_per_model))
        h = result.metrics_per_model[headline_name]
        md.append(f"| 主胜 | {h.get('home_win_count', 0)} | {_fmt_pct(h.get('home_win_hit_rate'))} | {_fmt_pct(h.get('home_win_average_probability'))} |")
        md.append(f"| 平局 | {h.get('draw_count', 0)} | {_fmt_pct(h.get('draw_hit_rate'))} | {_fmt_pct(h.get('draw_average_probability'))} |")
        md.append(f"| 客胜 | {h.get('away_win_count', 0)} | {_fmt_pct(h.get('away_win_hit_rate'))} | {_fmt_pct(h.get('away_win_average_probability'))} |")
    else:
        md.append("| — | — | — | — |")
    md.append("")
    # 4. 概率分桶
    md.append("## 4. 概率校准情况")
    md.append("")
    if result.metrics_per_model:
        headline = next(iter(result.metrics_per_model.values()))
        buckets = headline.get("buckets") or []
        if buckets:
            md.append("| 概率区间 | 样本数 | 平均置信度 | 实际命中率 | 差值 |")
            md.append("| --- | --- | --- | --- | --- |")
            for b in buckets:
                gap = b.get("calibration_gap")
                if gap is None:
                    gap_s = "—"
                else:
                    sign = "+" if gap >= 0 else ""
                    gap_s = f"{sign}{gap:.1%}"
                md.append(
                    f"| {b['bucket']} | {b['match_count']} | "
                    f"{_fmt_pct(b.get('average_confidence'))} | "
                    f"{_fmt_pct(b.get('actual_accuracy'))} | {gap_s} |"
                )
        else:
            md.append("| — | — | — | — | — |")
    else:
        md.append("| — | — | — | — | — |")
    md.append("")
    # 5. 模型对比
    md.append("## 5. 模型对比")
    md.append("")
    if result.metrics_per_model:
        md.append("| 模型 | Accuracy | Log Loss | Brier Score | ECE | 测试样本数 |")
        md.append("| --- | --- | --- | --- | --- | --- |")
        for name, m in result.metrics_per_model.items():
            md.append(
                f"| {_model_cn(name)} | {_fmt_pct(m.get('accuracy'))} | "
                f"{_fmt_float(m.get('log_loss'))} | {_fmt_float(m.get('brier_score'))} | "
                f"{_fmt_float(m.get('expected_calibration_error'))} | "
                f"{m.get('tested_matches', 0)} |"
            )
    else:
        md.append("| — | — | — | — | — | — |")
    md.append("")
    if result.comparisons:
        best_ll = next((c for c in result.comparisons if c.get("best_model_by_log_loss")), None)
        best_acc = next((c for c in result.comparisons if c.get("best_model_by_accuracy")), None)
        if best_ll:
            md.append(
                f"> 在 {result.competition} {result.season_start}–{result.season_end} 的历史回测中，"
                f"**{_model_cn(best_ll['model_name'])}** 的 Log Loss 最低，"
                f"为 {_fmt_float(best_ll.get('log_loss'))}，说明它在概率质量上表现更好。"
                "**但这不代表未来比赛一定命中。**"
            )
        if best_acc:
            md.append(
                f"> 同区间内最高 Accuracy 来自 **{_model_cn(best_acc['model_name'])}**（{_fmt_pct(best_acc.get('accuracy'))}），"
                "仅作为参考信号。"
            )
        md.append("")
    # 6. 重要发现
    md.append("## 6. 重要发现")
    md.append("")
    if result.metrics_per_model:
        headline = next(iter(result.metrics_per_model.values()))
        findings: list[str] = []
        findings.extend(_finding_for_outcome(headline))
        findings.extend(_finding_for_calibration(headline))
        findings.extend(_finding_for_log_loss(headline))
        if not findings:
            findings.append("本次回测中各项指标在合理范围内，未发现需要特别说明的异常。")
        for f in findings:
            md.append(f"- {f}")
    else:
        md.append("- 本次回测没有可用数据，请检查赛事名或赛季范围。")
    md.append("")
    # 6.5 校准结果
    if result.calibrations:
        md.append("### 6.1 概率校准结果")
        md.append("")
        md.append("| 模型 | 方法 | 启用 | 校准前 Log Loss | 校准后 Log Loss | 校准前 ECE | 校准后 ECE | 说明 |")
        md.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for c in result.calibrations:
            before = c.get("before", {}) or {}
            after = c.get("after", {}) or {}
            md.append(
                f"| {_model_cn(c.get('model_name', ''))} | {c.get('calibration_method', 'none')} | "
                f"{'是' if c.get('enabled') else '否'} | "
                f"{_fmt_float(before.get('log_loss'))} | {_fmt_float(after.get('log_loss'))} | "
                f"{_fmt_float(before.get('expected_calibration_error'))} | "
                f"{_fmt_float(after.get('expected_calibration_error'))} | "
                f"{c.get('note', '')} |"
            )
        md.append("")
    # 7. 风险与限制
    md.append("## 7. 风险与限制")
    md.append("")
    md.append("- **历史回测结果不代表未来比赛一定准确。** 本系统只做数据分析参考，**不构成投注建议**。")
    md.append("- 回测过程中，每一场比赛预测只能使用该比赛日期之前的数据，避免未来数据泄漏。")
    md.append("- 当前免费数据源缺少 xG、伤停、首发阵容和实时盘口等关键变量，可能影响模型表现。")
    md.append("- 平局是低概率事件，受随机性影响最大，命中率往往显著低于主胜和客胜，这是足球预测中的常见现象。")
    md.append("- 任何模型都不可能对所有比赛准确，概率高低不等同于结果保证。")
    md.append("- 实际使用中请结合盘口、伤停、赛程压力等场外因素综合判断。")
    md.append("")
    return "\n".join(md)


def write_report(
    result: BacktestRunResult,
    path: Optional[str] = None,
    calibration: Optional[dict[str, Any]] = None,
) -> str:
    """Render and write the report to disk. Returns the absolute path."""
    if path is None:
        path = DEFAULT_REPORT_PATH
    md = render_report(result, calibration=calibration)
    import os
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(md)
    log.info("Backtest report written to %s", path)
    return path
