"use client";

/**
 * 第五阶段：模型对比卡。
 * 重点展示最佳模型（按 Log Loss、Accuracy、Brier）。
 */
import { Award, CheckCircle2, Sigma } from "lucide-react";
import type { BacktestComparisonResponse, ModelComparison } from "@/lib/types";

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

export function ModelComparisonCard({
  comparison,
}: {
  comparison: BacktestComparisonResponse | null;
}) {
  if (!comparison || comparison.comparison.length === 0) {
    return (
      <div className="card p-5 text-sm text-ink-400">
        暂无对比数据。
      </div>
    );
  }
  const bestBy = (key: "log_loss" | "accuracy" | "brier_score") => {
    return comparison.comparison.find((c) => {
      if (key === "log_loss") return c.best_model_by_log_loss;
      if (key === "accuracy") return c.best_model_by_accuracy;
      return c.best_model_by_brier;
    });
  };
  const bestLL = bestBy("log_loss");
  const bestAcc = bestBy("accuracy");
  const bestBrier = bestBy("brier_score");

  return (
    <div className="card p-5 border-ink-700/60 bg-ink-850/50 space-y-4">
      <div>
        <h2 className="font-heading text-base font-bold text-ink-100">模型对比</h2>
        <p className="text-[11px] text-ink-400 mt-0.5 leading-relaxed">
          {comparison.note}
        </p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <BestTile
          title="Log Loss 最低"
          modelName={bestLL ? MODEL_CN[bestLL.model_name] || bestLL.model_name : "—"}
          value={bestLL ? fmtFloat(bestLL.log_loss) : "—"}
          hint="概率质量最佳"
          icon={<Sigma className="h-4 w-4" aria-hidden />}
        />
        <BestTile
          title="Accuracy 最高"
          modelName={bestAcc ? MODEL_CN[bestAcc.model_name] || bestAcc.model_name : "—"}
          value={bestAcc ? fmtPct(bestAcc.accuracy) : "—"}
          hint="最高概率选项命中率"
          icon={<Award className="h-4 w-4" aria-hidden />}
          accent="good"
        />
        <BestTile
          title="Brier 最低"
          modelName={bestBrier ? MODEL_CN[bestBrier.model_name] || bestBrier.model_name : "—"}
          value={bestBrier ? fmtFloat(bestBrier.brier_score) : "—"}
          hint="概率均方误差最小"
          icon={<CheckCircle2 className="h-4 w-4" aria-hidden />}
        />
      </div>
      <div className="space-y-2">
        {comparison.comparison.map((c) => (
          <ComparisonRow key={c.model_name} c={c} />
        ))}
      </div>
    </div>
  );
}

function BestTile({
  title,
  modelName,
  value,
  hint,
  icon,
  accent = "default",
}: {
  title: string;
  modelName: string;
  value: string;
  hint: string;
  icon: React.ReactNode;
  accent?: "default" | "good";
}) {
  return (
    <div
      className={[
        "rounded-lg border px-4 py-3",
        accent === "good"
          ? "border-emerald-500/30 bg-emerald-500/5"
          : "border-ink-700/50 bg-ink-900/50",
      ].join(" ")}
    >
      <div className="flex items-center gap-1.5 text-[10.5px] uppercase tracking-wider text-ink-400">
        {icon}
        <span className="font-semibold">{title}</span>
      </div>
      <p className="mt-1 text-2xl font-black font-heading stat-num text-ink-100">
        {value}
      </p>
      <p className="mt-0.5 text-[11px] text-ink-400">
        {modelName} · {hint}
      </p>
    </div>
  );
}

function ComparisonRow({ c }: { c: ModelComparison }) {
  return (
    <div className="rounded-lg border border-ink-700/40 bg-ink-900/30 p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-semibold text-ink-100">
          {MODEL_CN[c.model_name] || c.model_name}
        </p>
        <div className="flex flex-wrap gap-2 text-[10.5px]">
          {c.best_model_by_log_loss ? <Pill text="Log Loss 最佳" /> : null}
          {c.best_model_by_accuracy ? <Pill text="Accuracy 最佳" tone="good" /> : null}
          {c.best_model_by_brier ? <Pill text="Brier 最佳" /> : null}
        </div>
      </div>
      <div className="mt-1.5 grid grid-cols-2 gap-1.5 sm:grid-cols-4 text-[11px] text-ink-300">
        <span>Accuracy: {fmtPct(c.accuracy)}</span>
        <span>Log Loss: {fmtFloat(c.log_loss)}</span>
        <span>Brier: {fmtFloat(c.brier_score)}</span>
        <span>ECE: {fmtFloat(c.expected_calibration_error)}</span>
        <span>主胜: {fmtPct(c.home_win_hit_rate)}</span>
        <span>平局: {fmtPct(c.draw_hit_rate)}</span>
        <span>客胜: {fmtPct(c.away_win_hit_rate)}</span>
        <span>样本: {c.tested_matches}</span>
      </div>
      {c.note ? <p className="mt-2 text-[11px] text-ink-400 leading-relaxed">{c.note}</p> : null}
    </div>
  );
}

function Pill({ text, tone = "default" }: { text: string; tone?: "default" | "good" }) {
  return (
    <span
      className={[
        "rounded-full px-2 py-0.5 font-bold",
        tone === "good"
          ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
          : "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30",
      ].join(" ")}
    >
      {text}
    </span>
  );
}
