"use client";

/**
 * 第五阶段：每个模型的回测指标表格。
 */
import type { BacktestMetric } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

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

function best(values: Array<number | null | undefined>, mode: "max" | "min"): number | null {
  let best: number | null = null;
  for (const v of values) {
    if (v === null || v === undefined || !Number.isFinite(v)) continue;
    if (best === null) {
      best = v;
      continue;
    }
    if (mode === "max" && v > best) best = v;
    else if (mode === "min" && v < best) best = v;
  }
  return best;
}

function isBest(
  v: number | null | undefined,
  best: number | null,
  mode: "max" | "min",
): boolean {
  if (v === null || v === undefined || !Number.isFinite(v) || best === null) return false;
  if (mode === "max") return v >= best - 1e-9;
  return v <= best + 1e-9;
}

export function BacktestMetricTable({ metrics }: { metrics: BacktestMetric[] }) {
  const { t } = useLanguage();
  if (metrics.length === 0) {
    return (
      <div className="card p-5 text-sm text-ink-400">
        暂无指标数据，请先运行回测。
      </div>
    );
  }
  const bestAcc = best(metrics.map((m) => m.accuracy), "max");
  const bestLL = best(metrics.map((m) => m.log_loss), "min");
  const bestBrier = best(metrics.map((m) => m.brier_score), "min");
  const bestECE = best(metrics.map((m) => m.expected_calibration_error), "min");
  const bestHome = best(metrics.map((m) => m.home_win_hit_rate), "max");
  const bestDraw = best(metrics.map((m) => m.draw_hit_rate), "max");
  const bestAway = best(metrics.map((m) => m.away_win_hit_rate), "max");
  return (
    <div className="card overflow-hidden border-ink-700/60 bg-ink-850/50">
      <div className="border-b border-ink-700/50 px-5 py-3">
        <h2 className="font-heading text-base font-bold text-ink-100">模型指标对比</h2>
        <p className="text-[11px] text-ink-400 mt-0.5">
          每列最大值/最小值（取决于指标方向）会高亮。所有数字均来自历史回测样本，**不代表未来比赛一定命中**。
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-xs">
          <thead className="bg-ink-900/50 text-ink-400">
            <tr>
              <th className="px-4 py-2.5 text-left font-semibold tracking-wide">模型</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("backtest.accuracy")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("backtest.logLoss")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("backtest.brierScore")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("backtest.ece")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">主胜</th>
              <th className="px-4 py-2.5 text-right font-semibold">平局</th>
              <th className="px-4 py-2.5 text-right font-semibold">客胜</th>
              <th className="px-4 py-2.5 text-right font-semibold">样本数</th>
            </tr>
          </thead>
          <tbody>
            {metrics.map((m) => (
              <tr
                key={m.model_name}
                className="border-t border-ink-700/30 hover:bg-ink-800/30 transition-colors"
              >
                <td className="px-4 py-2.5 text-ink-100 font-semibold">
                  {MODEL_CN[m.model_name] || m.model_name}
                </td>
                <Cell value={fmtPct(m.accuracy)} best={isBest(m.accuracy, bestAcc, "max")} />
                <Cell value={fmtFloat(m.log_loss)} best={isBest(m.log_loss, bestLL, "min")} />
                <Cell value={fmtFloat(m.brier_score)} best={isBest(m.brier_score, bestBrier, "min")} />
                <Cell value={fmtFloat(m.expected_calibration_error)} best={isBest(m.expected_calibration_error, bestECE, "min")} />
                <Cell value={fmtPct(m.home_win_hit_rate)} best={isBest(m.home_win_hit_rate, bestHome, "max")} />
                <Cell value={fmtPct(m.draw_hit_rate)} best={isBest(m.draw_hit_rate, bestDraw, "max")} />
                <Cell value={fmtPct(m.away_win_hit_rate)} best={isBest(m.away_win_hit_rate, bestAway, "max")} />
                <td className="px-4 py-2.5 text-right text-ink-300 font-mono">
                  {m.tested_matches}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Cell({ value, best }: { value: string; best: boolean }) {
  return (
    <td
      className={[
        "px-4 py-2.5 text-right font-mono",
        best ? "text-emerald-400 font-semibold" : "text-ink-200",
      ].join(" ")}
    >
      {value}
    </td>
  );
}
