"use client";

/**
 * Provider 健康状态表。
 */
import type { ProviderHealthEntry } from "@/lib/types";

const HEALTH_TONE: Record<string, string> = {
  ok: "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30",
  unconfigured: "bg-ink-800/60 text-ink-400 border border-ink-700/40",
  disabled: "bg-amber-500/10 text-amber-300 border border-amber-500/30",
  rate_limited: "bg-rose-500/10 text-rose-300 border border-rose-500/30",
  error: "bg-rose-500/10 text-rose-300 border border-rose-500/30",
  degraded: "bg-amber-500/10 text-amber-300 border border-amber-500/30",
};

export function ProviderHealthTable({ entries }: { entries: ProviderHealthEntry[] }) {
  if (entries.length === 0) {
    return <div className="card p-5 text-sm text-ink-400">暂无数据源数据。</div>;
  }
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="border-b border-ink-700/50 px-4 py-2.5">
        <p className="text-sm font-bold text-ink-100">Provider 健康状态</p>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-[11.5px]">
          <thead className="bg-ink-900/50 text-ink-400">
            <tr>
              <th className="px-3 py-2 text-left font-semibold">数据源</th>
              <th className="px-3 py-2 text-center font-semibold">状态</th>
              <th className="px-3 py-2 text-right font-semibold">今日调用</th>
              <th className="px-3 py-2 text-right font-semibold">每日上限</th>
              <th className="px-3 py-2 text-right font-semibold">缓存命中率</th>
              <th className="px-3 py-2 text-left font-semibold">最近错误</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e.provider} className="border-t border-ink-700/30">
                <td className="px-3 py-2 text-ink-100 font-semibold">{e.provider}</td>
                <td className="px-3 py-2 text-center">
                  <span
                    className={[
                      "rounded-full px-1.5 py-0.5 text-[10px] font-bold",
                      HEALTH_TONE[e.health] || HEALTH_TONE.degraded,
                    ].join(" ")}
                  >
                    {e.health}
                  </span>
                </td>
                <td className="px-3 py-2 text-right text-ink-300 font-mono">{e.used_today}</td>
                <td className="px-3 py-2 text-right text-ink-300 font-mono">{e.daily_limit}</td>
                <td className="px-3 py-2 text-right text-ink-300 font-mono">
                  {(e.cache_hit_rate * 100).toFixed(1)}%
                </td>
                <td className="px-3 py-2 text-rose-300/80 font-mono">
                  {e.last_error || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
