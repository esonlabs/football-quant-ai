"use client";

/**
 * 概率修正卡片（Probability Adjustment）
 * 展示特征层在集成模型基础上做的 *小幅* 概率校准。
 * 明确告知用户：
 *  - 这是特征层的小幅校准，最大幅度 6%
 *  - 不构成任何结果保证
 */

import type { ModelOutcomeProb, ProbabilityAdjustment as TAdjustment } from "@/lib/types";

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

function arrow(delta: number): { glyph: string; color: string } {
  if (delta > 0.001) return { glyph: "▲", color: "text-emerald-400" };
  if (delta < -0.001) return { glyph: "▼", color: "text-rose-400" };
  return { glyph: "—", color: "text-ink-500" };
}

function row(label: string, before: number, after: number, color: string) {
  const a = arrow(after - before);
  return (
    <li className="flex items-center justify-between py-1.5 border-b border-ink-700/20 last:border-b-0">
      <span className="text-ink-400">{label}</span>
      <div className="flex items-center gap-2 font-mono">
        <span className="text-ink-400">{fmtPct(before)}</span>
        <span className="text-ink-700">→</span>
        <span className={`stat-num font-bold ${color}`}>{fmtPct(after)}</span>
        <span className={`text-[10px] ${a.color}`}>{a.glyph}</span>
      </div>
    </li>
  );
}

export function ProbabilityAdjustmentCard({
  adj,
  homeTeam,
  awayTeam,
}: {
  adj: TAdjustment | null | undefined;
  homeTeam: string;
  awayTeam: string;
}) {
  if (!adj) {
    return (
      <div className="card p-5 border-ink-700/50 shadow-md">
        <h3 className="mb-3 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
          特征层概率校准
        </h3>
        <p className="text-sm text-ink-500">本次未提供特征层校准信息。</p>
      </div>
    );
  }
  const b: ModelOutcomeProb = adj.before_adjustment;
  const a: ModelOutcomeProb = adj.after_adjustment;
  const maxShift = adj.max_probability_shift * 100;
  return (
    <div className="card p-5 border-ink-700/50 shadow-md">
      <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
        特征层概率校准
      </h3>
      <ul className="space-y-1 text-xs">
        {row(`${homeTeam} 主胜`, b.home_win, a.home_win, "text-accent-homeGlow")}
        {row("平局", b.draw, a.draw, "text-accent-drawGlow")}
        {row(`${awayTeam} 客胜`, b.away_win, a.away_win, "text-accent-awayGlow")}
      </ul>
      <div className="mt-3 text-[11px] text-ink-500 space-y-1">
        <p>
          最大调整幅度：<span className="font-mono text-ink-300">{maxShift.toFixed(0)}%</span>
          {!adj.adjustment_applied ? "（本次未做实质性调整）" : ""}
        </p>
        {adj.adjustment_reason ? (
          <p className="leading-relaxed">{adj.adjustment_reason}</p>
        ) : null}
        <p className="text-ink-600">
          提示：特征层仅做小幅校准，不构成任何结果保证。
        </p>
      </div>
    </div>
  );
}
