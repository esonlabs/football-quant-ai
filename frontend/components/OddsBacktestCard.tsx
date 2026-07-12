"use client";

/**
 * 赔率价值回测结果卡 (Phase 6)。
 * 展示：positive EV 数量、命中率、平均 EV、平均 edge、平均理论暴露等。
 */
import { Sigma } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

interface OddsBacktestMetrics {
  total_with_odds: number;
  total_tested: number;
  total_skipped: number;
  positive_ev_count: number;
  positive_ev_hit_rate: number | null;
  average_ev: number | null;
  average_edge: number | null;
  average_theoretical_exposure: number | null;
  high_overround_count: number;
  signal_breakdown: Record<string, { n: number; hit_rate: number | null; avg_ev: number | null; avg_exposure: number | null }>;
  coverage_rate: number;
  average_overround: number | null;
  high_overround_rate: number | null;
}

function fmtPct(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function OddsBacktestCard({ metrics }: { metrics: OddsBacktestMetrics | null }) {
  const { t } = useLanguage();
  if (!metrics) {
    return (
      <div className="card p-5 text-sm text-ink-400 border-ink-700/60 bg-ink-850/50">
        尚未运行赔率价值回测。
      </div>
    );
  }
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sigma className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <h2 className="font-heading text-base font-bold text-ink-100">赔率价值回测摘要</h2>
        </div>
        <p className="text-[10.5px] text-ink-500 leading-relaxed">基于真实赔率的回测样本</p>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="测试比赛数" value={String(metrics.total_tested)} />
        <Stat label="有赔率样本" value={String(metrics.total_with_odds)} />
        <Stat label="赔率覆盖率" value={fmtPct(metrics.coverage_rate, 1)} />
        <Stat label="平均 overround" value={metrics.average_overround === null ? "—" : fmtPct(metrics.average_overround, 2)} />
        <Stat label={t("backtest.positiveEvCount")} value={String(metrics.positive_ev_count)} />
        <Stat label={t("backtest.positiveEvHitRate")} value={fmtPct(metrics.positive_ev_hit_rate, 1)} />
        <Stat label="平均 EV" value={fmtPct(metrics.average_ev, 2)} />
        <Stat label="平均 Edge" value={fmtPct(metrics.average_edge, 2)} />
        <Stat label="平均理论暴露" value={fmtPct(metrics.average_theoretical_exposure, 2)} />
        <Stat label="高水位比赛" value={String(metrics.high_overround_count)} />
        <Stat label="高水位占比" value={fmtPct(metrics.high_overround_rate, 1)} />
        <Stat label="跳过比赛" value={String(metrics.total_skipped)} />
      </div>
      {metrics.signal_breakdown && Object.keys(metrics.signal_breakdown).length > 0 ? (
        <div className="space-y-1.5">
          <p className="text-[10.5px] uppercase tracking-wider text-ink-400">信号等级分布</p>
          <div className="overflow-x-auto">
            <table className="min-w-full text-[11.5px]">
              <thead className="text-ink-400">
                <tr>
                  <th className="px-3 py-1.5 text-left font-semibold">等级</th>
                  <th className="px-3 py-1.5 text-right font-semibold">样本数</th>
                  <th className="px-3 py-1.5 text-right font-semibold">命中率</th>
                  <th className="px-3 py-1.5 text-right font-semibold">平均 EV</th>
                  <th className="px-3 py-1.5 text-right font-semibold">平均理论暴露</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(metrics.signal_breakdown).map(([k, v]) => (
                  <tr key={k} className="border-t border-ink-700/30">
                    <td className="px-3 py-1.5 text-ink-200">{k}</td>
                    <td className="px-3 py-1.5 text-right text-ink-300 font-mono">{v.n}</td>
                    <td className="px-3 py-1.5 text-right text-ink-300 font-mono">{fmtPct(v.hit_rate, 1)}</td>
                    <td className="px-3 py-1.5 text-right text-ink-300 font-mono">{fmtPct(v.avg_ev, 2)}</td>
                    <td className="px-3 py-1.5 text-right text-ink-300 font-mono">{fmtPct(v.avg_exposure, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
      <p className="text-[10.5px] uppercase tracking-wider text-ink-400">{label}</p>
      <p className="text-sm font-mono text-ink-200">{value}</p>
    </div>
  );
}
