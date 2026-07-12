"use client";

/**
 * 时间衰减 ELO 卡片（Elo Decay）
 * 同时展示普通 ELO 和时间衰减 ELO，并显示半衰期。
 * 时间衰减 ELO 越近的比赛权重越高，越能反映"当下"水平。
 */

import type { FeatureSummary } from "@/lib/types";

function fmt(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return v.toFixed(digits);
}

export function EloDecayCard({
  summary,
  homeTeam,
  awayTeam,
}: {
  summary: FeatureSummary | null | undefined;
  homeTeam: string;
  awayTeam: string;
}) {
  if (!summary) {
    return (
      <div className="card p-5 border-ink-700/50 shadow-md">
        <h3 className="mb-3 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
          时间衰减 ELO
        </h3>
        <p className="text-sm text-ink-500">暂无 ELO 数据</p>
      </div>
    );
  }
  const halfLife = summary.half_life_days ?? 365;
  const decayGap = summary.decay_elo_gap ?? 0;
  const gapWord =
    decayGap > 5 ? "主队占优" : decayGap < -5 ? "客队占优" : "双方接近";

  return (
    <div className="card p-5 border-ink-700/50 shadow-md">
      <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
        时间衰减 ELO
      </h3>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg border border-accent-home/20 bg-accent-home/5 p-3 text-center">
          <p className="label text-accent-homeGlow">主队 {homeTeam}</p>
          <p className="mt-1 text-[10px] text-ink-500">普通 ELO · 衰减 ELO</p>
          <p className="mt-1 font-mono font-black stat-num text-accent-homeGlow text-lg">
            {fmt(summary.home_elo)} · {fmt(summary.home_decay_elo)}
          </p>
        </div>
        <div className="rounded-lg border border-accent-away/20 bg-accent-away/5 p-3 text-center">
          <p className="label text-accent-awayGlow">客队 {awayTeam}</p>
          <p className="mt-1 text-[10px] text-ink-500">普通 ELO · 衰减 ELO</p>
          <p className="mt-1 font-mono font-black stat-num text-accent-awayGlow text-lg">
            {fmt(summary.away_elo)} · {fmt(summary.away_decay_elo)}
          </p>
        </div>
      </div>

      <ul className="space-y-2 text-xs">
        <li className="flex items-center justify-between">
          <span className="text-ink-400">时间衰减 ELO 差值（主 - 客）</span>
          <span
            className={
              decayGap > 0
                ? "stat-num font-bold text-accent-homeGlow"
                : decayGap < 0
                  ? "stat-num font-bold text-accent-awayGlow"
                  : "stat-num font-mono text-ink-200"
            }
          >
            {decayGap > 0 ? "+" : ""}
            {fmt(decayGap)}
          </span>
        </li>
        <li className="flex items-center justify-between">
          <span className="text-ink-400">半衰期</span>
          <span className="stat-num font-mono text-ink-200">
            {Math.round(Number(halfLife))} 天
          </span>
        </li>
        <li className="flex items-center justify-between">
          <span className="text-ink-400">综合判断</span>
          <span className="text-ink-200 font-medium">{gapWord}</span>
        </li>
      </ul>

      <p className="mt-3 text-[11px] leading-relaxed text-ink-500">
        时间衰减 ELO 会让近期比赛权重更高、较早比赛权重更低，
        365 天前的比赛权重约为 0.5，730 天前约为 0.25。
      </p>
    </div>
  );
}
