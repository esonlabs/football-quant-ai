"use client";

import { useEffect, useState } from "react";
import { ApiError, getAdminBillingEvents, getAdminSubscriptions } from "@/lib/api";
import { AdminGuard } from "@/components/AdminGuard";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { EmptyState } from "@/components/EmptyState";
import { Loader2 } from "lucide-react";
import type { AdminBillingEvent, AdminSubscription } from "@/lib/types";

export default function AdminBillingPage() {
  return (
    <AdminGuard>
      <BillingBody />
    </AdminGuard>
  );
}

function BillingBody() {
  const [subs, setSubs] = useState<AdminSubscription[]>([]);
  const [events, setEvents] = useState<AdminBillingEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const [s, e] = await Promise.all([
          getAdminSubscriptions({ limit: 100 }),
          getAdminBillingEvents({ limit: 50 }),
        ]);
        setSubs(s.items);
        setEvents(e.items);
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
        <h1 className="text-2xl font-semibold text-ink-100">订阅与计费事件</h1>
        <p className="text-sm text-ink-400">订阅状态来自 Creem Webhook，绝不伪造。</p>
      </header>

      <section>
        <h2 className="text-sm font-semibold text-ink-200 mb-2">订阅列表</h2>
        {subs.length === 0 ? (
          <EmptyState title="尚无订阅" description="一旦用户通过 Creem 完成支付，订阅将出现在这里。" />
        ) : (
          <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
            <table className="w-full text-xs text-ink-300">
              <thead>
                <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                  <th className="px-2 py-1.5 text-left">用户</th>
                  <th className="px-2 py-1.5 text-left">套餐</th>
                  <th className="px-2 py-1.5 text-left">状态</th>
                  <th className="px-2 py-1.5 text-left">周期</th>
                  <th className="px-2 py-1.5 text-left">取消标记</th>
                </tr>
              </thead>
              <tbody>
                {subs.map((s) => (
                  <tr key={s.subscription_id} className="border-t border-ink-800/60">
                    <td className="px-2 py-1.5 font-mono text-ink-100">{s.user_id}</td>
                    <td className="px-2 py-1.5 font-mono">{s.plan_code}</td>
                    <td className="px-2 py-1.5">{s.status}</td>
                    <td className="px-2 py-1.5">{s.current_period_start || "—"} → {s.current_period_end || "—"}</td>
                    <td className="px-2 py-1.5">{s.cancel_at_period_end ? "是" : "否"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2 className="text-sm font-semibold text-ink-200 mb-2">最近计费事件</h2>
        {events.length === 0 ? (
          <EmptyState title="暂无事件" description="Creem Webhook 事件会记录在这里。" />
        ) : (
          <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
            <table className="w-full text-xs text-ink-300">
              <thead>
                <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                  <th className="px-2 py-1.5 text-left">event_id</th>
                  <th className="px-2 py-1.5 text-left">类型</th>
                  <th className="px-2 py-1.5 text-left">用户</th>
                  <th className="px-2 py-1.5 text-left">订阅</th>
                  <th className="px-2 py-1.5 text-left">处理</th>
                  <th className="px-2 py-1.5 text-left">时间</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e) => (
                  <tr key={e.event_id} className="border-t border-ink-800/60">
                    <td className="px-2 py-1.5 font-mono text-ink-400">{e.event_id}</td>
                    <td className="px-2 py-1.5">{e.event_type}</td>
                    <td className="px-2 py-1.5 font-mono">{e.user_id || "—"}</td>
                    <td className="px-2 py-1.5 font-mono">{e.subscription_id || "—"}</td>
                    <td className="px-2 py-1.5">{e.processed ? "✓" : "✗"} {e.error ? `· ${e.error}` : ""}</td>
                    <td className="px-2 py-1.5 text-ink-500">{e.created_at || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <RiskDisclaimer />
    </div>
  );
}