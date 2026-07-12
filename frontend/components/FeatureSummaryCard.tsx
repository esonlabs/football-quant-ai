"use client";

/**
 * 特征摘要卡片（Feature Summary）
 * 展示主客两队近 5 场的场均积分、场均进球、场均失球。
 * 数据缺失时显示 "—"，绝不臆造。
 */

import type { FeatureSummary } from "@/lib/types";

function fmt(v: number | null | undefined, digits = 2, suffix = ""): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${v.toFixed(digits)}${suffix}`;
}

export function FeatureSummaryCard({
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
          特征摘要（近 5 场）
        </h3>
        <p className="text-sm text-ink-500">暂无特征摘要数据</p>
      </div>
    );
  }
  const rows: { label: string; home: string; away: string; better?: "home" | "away" | "tie" }[] = [
    {
      label: "场均积分",
      home: fmt(summary.home_points_per_match_last_5, 2),
      away: fmt(summary.away_points_per_match_last_5, 2),
      better: cmp(summary.home_points_per_match_last_5, summary.away_points_per_match_last_5),
    },
    {
      label: "场均进球",
      home: fmt(summary.home_goals_for_per_match_last_5, 2),
      away: fmt(summary.away_goals_for_per_match_last_5, 2),
      better: cmp(summary.home_goals_for_per_match_last_5, summary.away_goals_for_per_match_last_5),
    },
    {
      label: "场均失球",
      home: fmt(summary.home_goals_against_per_match_last_5, 2),
      away: fmt(summary.away_goals_against_per_match_last_5, 2),
      // 失球越少越好
      better: cmpInv(summary.home_goals_against_per_match_last_5, summary.away_goals_against_per_match_last_5),
    },
    {
      label: "胜率",
      home: fmt((summary.home_win_rate_last_5 ?? 0) * 100, 1, "%"),
      away: fmt((summary.away_win_rate_last_5 ?? 0) * 100, 1, "%"),
      better: cmp(summary.home_win_rate_last_5, summary.away_win_rate_last_5),
    },
  ];
  return (
    <div className="card p-5 border-ink-700/50 shadow-md">
      <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
        特征摘要（近 5 场）
      </h3>
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg border border-accent-home/20 bg-accent-home/5 p-3 text-center">
          <p className="label text-accent-homeGlow">主队 {homeTeam}</p>
          <p className="mt-1 text-xs text-ink-400 font-mono">近 5 场</p>
        </div>
        <div className="rounded-lg border border-accent-away/20 bg-accent-away/5 p-3 text-center">
          <p className="label text-accent-awayGlow">客队 {awayTeam}</p>
          <p className="mt-1 text-xs text-ink-400 font-mono">近 5 场</p>
        </div>
      </div>
      <ul className="space-y-2.5 text-xs">
        {rows.map((r) => (
          <li
            key={r.label}
            className="flex items-center justify-between gap-2 py-1.5 border-b border-ink-700/20 last:border-b-0"
          >
            <span className="text-ink-400">{r.label}</span>
            <div className="flex items-center gap-3">
              <span
                className={
                  r.better === "home"
                    ? "stat-num font-bold text-accent-homeGlow"
                    : "stat-num font-mono text-ink-200"
                }
              >
                {r.home}
              </span>
              <span className="text-ink-700">vs</span>
              <span
                className={
                  r.better === "away"
                    ? "stat-num font-bold text-accent-awayGlow"
                    : "stat-num font-mono text-ink-200"
                }
              >
                {r.away}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function cmp(a: number | null | undefined, b: number | null | undefined): "home" | "away" | "tie" {
  if (a == null || b == null) return "tie";
  if (Math.abs(a - b) < 0.01) return "tie";
  return a > b ? "home" : "away";
}

function cmpInv(a: number | null | undefined, b: number | null | undefined): "home" | "away" | "tie" {
  // 越低越好（如失球）
  if (a == null || b == null) return "tie";
  if (Math.abs(a - b) < 0.01) return "tie";
  return a < b ? "home" : "away";
}
