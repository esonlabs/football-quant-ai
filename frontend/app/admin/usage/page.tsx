"use client";

import { useEffect, useState } from "react";
import { ApiError, getAdminProviderCosts, getAdminSystemHealth, getAdminUsage } from "@/lib/api";
import { AdminGuard } from "@/components/AdminGuard";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { Loader2 } from "lucide-react";
import type { AdminProviderCost, AdminSystemHealth, AdminUsage } from "@/lib/types";

export default function AdminUsagePage() {
  return (
    <AdminGuard>
      <UsageBody />
    </AdminGuard>
  );
}

function UsageBody() {
  const [usage, setUsage] = useState<AdminUsage | null>(null);
  const [costs, setCosts] = useState<AdminProviderCost[]>([]);
  const [health, setHealth] = useState<AdminSystemHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const [u, c, h] = await Promise.all([
          getAdminUsage(),
          getAdminProviderCosts(),
          getAdminSystemHealth(),
        ]);
        setUsage(u);
        setCosts(c.items);
        setHealth(h);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "无法读取");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) {
    return (
      <div className="card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300">
        <Loader2 className="h-4 w-4 animate-spin" /> 读取中...
      </div>
    );
  }
  if (error) return <div className="card border-rose-500/30 bg-rose-500/5 p-6 text-rose-300 text-sm">{error}</div>;

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header>
        <h1 className="text-2xl font-semibold text-ink-100">使用量与系统健康</h1>
        <p className="text-sm text-ink-400">14 天使用量趋势、Provider 成本估算与系统健康状态。</p>
      </header>

      {health ? (
        <section className="card border-ink-700/50 bg-ink-850/40 p-4 grid grid-cols-2 gap-3 text-xs text-ink-300 sm:grid-cols-3">
          <p>数据库连接：<span className={health.database_connected ? "text-emerald-300" : "text-rose-300"}>{health.database_connected ? "✓" : "✗"}</span></p>
          <p>套餐种子：<span className={health.plan_seed_present ? "text-emerald-300" : "text-amber-300"}>{health.plan_seed_present ? "✓" : "缺失"}</span></p>
          <p>Google OAuth：<span className={health.google_oauth_configured ? "text-emerald-300" : "text-ink-500"}>{health.google_oauth_configured ? "已配置" : "未配置"}</span></p>
          <p>Creem：<span className={health.creem_configured ? "text-emerald-300" : "text-ink-500"}>{health.creem_configured ? "已配置" : "未配置"}</span></p>
          <p>Resend：<span className={health.resend_configured ? "text-emerald-300" : "text-ink-500"}>{health.resend_configured ? "已配置" : "未配置"}</span></p>
          <p>Provider 已配置：<span className="font-mono">{health.providers_configured.join(", ") || "—"}</span></p>
          <p>API 版本：<span className="font-mono">{health.version}</span></p>
        </section>
      ) : null}

      {usage ? (
        <section className="card border-ink-700/50 bg-ink-850/40 p-4 space-y-2">
          <h3 className="font-heading text-sm font-bold text-ink-100">今日使用</h3>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs text-ink-300">
            <p>预测：<span className="font-mono text-ink-100">{usage.today.predictions}</span></p>
            <p>赔率分析：<span className="font-mono text-ink-100">{usage.today.odds_analyses}</span></p>
            <p>回测：<span className="font-mono text-ink-100">{usage.today.backtests}</span></p>
            <p>报告导出：<span className="font-mono text-ink-100">{usage.today.report_exports}</span></p>
          </div>
          {Object.keys(usage.series || {}).length > 0 ? (
            <div className="mt-3 space-y-3">
              {Object.entries(usage.series).map(([k, points]) => (
                <div key={k}>
                  <p className="text-[11px] text-ink-400 mb-1">{k}（最近 14 天）</p>
                  <div className="flex items-end gap-1 h-12">
                    {points.map((p) => {
                      const max = Math.max(1, ...points.map((q) => q.count));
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
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="card border-ink-700/50 bg-ink-850/40 p-4 space-y-2">
        <h3 className="font-heading text-sm font-bold text-ink-100">Provider 成本估算</h3>
        {costs.length === 0 ? (
          <p className="text-xs text-ink-500">未配置任何数据源。</p>
        ) : (
          <table className="w-full text-xs text-ink-300">
            <thead>
              <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                <th className="px-2 py-1.5 text-left">数据源</th>
                <th className="px-2 py-1.5 text-right">调用 (今日)</th>
                <th className="px-2 py-1.5 text-right">日上限</th>
                <th className="px-2 py-1.5 text-right">估算成本 USD</th>
                <th className="px-2 py-1.5 text-left">付费</th>
                <th className="px-2 py-1.5 text-left">缓存命中率</th>
              </tr>
            </thead>
            <tbody>
              {costs.map((c) => (
                <tr key={c.provider} className="border-t border-ink-800/60">
                  <td className="px-2 py-1.5 font-mono text-ink-100">{c.provider}</td>
                  <td className="px-2 py-1.5 text-right font-mono">{c.calls_today}</td>
                  <td className="px-2 py-1.5 text-right font-mono">{c.daily_limit}</td>
                  <td className="px-2 py-1.5 text-right font-mono">${c.estimated_cost_usd.toFixed(4)}</td>
                  <td className="px-2 py-1.5">{c.is_paid ? "是" : "否"}</td>
                  <td className="px-2 py-1.5">{(c.cache_hit_rate * 100).toFixed(0)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="text-[11px] text-ink-500">成本估算仅供参考；真实账单以 Provider 后台为准。</p>
      </section>

      <RiskDisclaimer />
    </div>
  );
}