"use client";

import type { AdminUsage } from "@/lib/types";

export function AdminUsageChart({ usage }: { usage: AdminUsage }) {
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs text-ink-300">
        <p>预测：<span className="font-mono text-ink-100">{usage.today.predictions}</span></p>
        <p>赔率分析：<span className="font-mono text-ink-100">{usage.today.odds_analyses}</span></p>
        <p>回测：<span className="font-mono text-ink-100">{usage.today.backtests}</span></p>
        <p>报告导出：<span className="font-mono text-ink-100">{usage.today.report_exports}</span></p>
      </div>
      {Object.keys(usage.series || {}).length > 0 ? (
        <div className="space-y-2">
          {Object.entries(usage.series).map(([k, points]) => {
            const max = Math.max(1, ...points.map((p) => p.count));
            return (
              <div key={k}>
                <p className="text-[11px] text-ink-400 mb-1">{k}（最近 14 天）</p>
                <div className="flex items-end gap-1 h-12">
                  {points.map((p) => {
                    const h = Math.max(2, Math.round((p.count / max) * 48));
                    return (
                      <div
                        key={p.date}
                        title={`${p.date}: ${p.count}`}
                        className="w-2 rounded-sm bg-accent-home/70"
                        style={{ height: `${h}px` }}
                      />
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
