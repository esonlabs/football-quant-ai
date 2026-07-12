"use client";

/**
 * 第五阶段：回测总体表现摘要卡片。
 *
 * 展示：测试比赛数、跳过比赛数、最高 Accuracy、最低 Log Loss、
 *       最低 Brier Score、最佳模型、Calibration 信息。
 */
import { Award, Gauge, Target, TrendingUp } from "lucide-react";
import type { BacktestMetric, BacktestRunInfo, BacktestRunResponse } from "@/lib/types";
import { StatCard } from "@/components/StatCard";

const MODEL_CN: Record<string, string> = {
  elo: "Elo",
  poisson: "Poisson",
  dixon_coles: "Dixon-Coles",
  ensemble: "Ensemble",
  adaptive_ensemble: "Adaptive Ensemble",
  feature_adjusted_ensemble: "Legacy FAE",
};

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

function fmtFloat(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return v.toFixed(digits);
}

function bestModelBy(metrics: BacktestMetric[], key: "accuracy" | "log_loss" | "brier_score", mode: "max" | "min"): string {
  let best: string | null = null;
  let bestVal: number | null = null;
  for (const m of metrics) {
    const v = (m as unknown as Record<string, number | null | undefined>)[key];
    if (v === null || v === undefined || !Number.isFinite(v)) continue;
    if (bestVal === null) {
      best = m.model_name;
      bestVal = v;
      continue;
    }
    if (mode === "max" && v > bestVal) {
      best = m.model_name;
      bestVal = v;
    } else if (mode === "min" && v < bestVal) {
      best = m.model_name;
      bestVal = v;
    }
  }
  return best ?? "—";
}

export function BacktestSummaryCard({
  run,
  metrics,
}: {
  run: BacktestRunInfo | null;
  metrics: BacktestMetric[];
}) {
  if (!run) return null;
  const testedPerModel = metrics.length > 0
    ? Math.round(run.tested_matches / Math.max(metrics.length, 1))
    : 0;
  const skippedPerModel = metrics.length > 0
    ? Math.round(run.skipped_matches / Math.max(metrics.length, 1))
    : 0;
  const bestAcc = bestModelBy(metrics, "accuracy", "max");
  const bestLogLoss = bestModelBy(metrics, "log_loss", "min");
  const bestBrier = bestModelBy(metrics, "brier_score", "min");
  const minLL = metrics.reduce<number | null>((acc, m) => {
    if (m.log_loss === null || m.log_loss === undefined) return acc;
    if (acc === null) return m.log_loss;
    return Math.min(acc, m.log_loss);
  }, null);
  const minBrier = metrics.reduce<number | null>((acc, m) => {
    if (m.brier_score === null || m.brier_score === undefined) return acc;
    if (acc === null) return m.brier_score;
    return Math.min(acc, m.brier_score);
  }, null);
  const maxAcc = metrics.reduce<number | null>((acc, m) => {
    if (m.accuracy === null || m.accuracy === undefined) return acc;
    if (acc === null) return m.accuracy;
    return Math.max(acc, m.accuracy);
  }, null);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 className="font-heading text-lg font-bold text-ink-100">回测摘要</h2>
          <p className="text-xs text-ink-400 mt-0.5">
            {run.competition} · {run.season_start} – {run.season_end} · run_id = {run.run_id}
          </p>
        </div>
        <div className="text-[11px] text-ink-500 leading-relaxed text-right max-w-md">
          每一场比赛的预测只使用该比赛日期之前的历史数据，避免未来数据泄漏。
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        <StatCard
          title="测试比赛数"
          value={testedPerModel}
          hint={`候选 ${run.total_candidate_matches} 场`}
          icon={<Target className="h-4 w-4" aria-hidden />}
          accent="default"
        />
        <StatCard
          title="跳过比赛数"
          value={skippedPerModel}
          hint="赛前样本不足"
          icon={<Target className="h-4 w-4" aria-hidden />}
          accent="warn"
        />
        <StatCard
          title="最高 Accuracy"
          value={fmtPct(maxAcc)}
          hint={MODEL_CN[bestAcc] || bestAcc}
          icon={<Award className="h-4 w-4" aria-hidden />}
          accent="good"
        />
        <StatCard
          title="最低 Log Loss"
          value={fmtFloat(minLL)}
          hint={MODEL_CN[bestLogLoss] || bestLogLoss}
          icon={<Gauge className="h-4 w-4" aria-hidden />}
          accent="good"
        />
        <StatCard
          title="最低 Brier"
          value={fmtFloat(minBrier)}
          hint={MODEL_CN[bestBrier] || bestBrier}
          icon={<TrendingUp className="h-4 w-4" aria-hidden />}
          accent="good"
        />
        <StatCard
          title="状态"
          value={run.status}
          hint={`校准：${run.calibration_method || "none"}`}
          icon={<Award className="h-4 w-4" aria-hidden />}
          accent="default"
        />
      </div>
    </div>
  );
}
