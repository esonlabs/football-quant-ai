"use client";

import type { AdminSubscription, AdminBillingEvent } from "@/lib/types";

export function AdminBillingTable({
  subs,
  events,
}: {
  subs: AdminSubscription[];
  events: AdminBillingEvent[];
}) {
  return (
    <div className="space-y-5">
      <section>
        <h3 className="text-sm font-semibold text-ink-200 mb-2">订阅</h3>
        <div className="overflow-x-auto rounded-lg border border-ink-700/40">
          <table className="w-full text-xs text-ink-300">
            <thead>
              <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                <th className="px-2 py-1.5 text-left">用户</th>
                <th className="px-2 py-1.5 text-left">套餐</th>
                <th className="px-2 py-1.5 text-left">状态</th>
                <th className="px-2 py-1.5 text-left">周期</th>
              </tr>
            </thead>
            <tbody>
              {subs.length === 0 ? (
                <tr><td colSpan={4} className="px-2 py-3 text-ink-500">暂无订阅</td></tr>
              ) : (
                subs.map((s) => (
                  <tr key={s.subscription_id} className="border-t border-ink-800/60">
                    <td className="px-2 py-1.5 font-mono text-ink-100">{s.user_id}</td>
                    <td className="px-2 py-1.5 font-mono">{s.plan_code}</td>
                    <td className="px-2 py-1.5">{s.status}</td>
                    <td className="px-2 py-1.5">{s.current_period_start || "—"} → {s.current_period_end || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h3 className="text-sm font-semibold text-ink-200 mb-2">计费事件</h3>
        <div className="overflow-x-auto rounded-lg border border-ink-700/40">
          <table className="w-full text-xs text-ink-300">
            <thead>
              <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
                <th className="px-2 py-1.5 text-left">event_id</th>
                <th className="px-2 py-1.5 text-left">类型</th>
                <th className="px-2 py-1.5 text-left">用户</th>
                <th className="px-2 py-1.5 text-left">处理</th>
                <th className="px-2 py-1.5 text-left">时间</th>
              </tr>
            </thead>
            <tbody>
              {events.length === 0 ? (
                <tr><td colSpan={5} className="px-2 py-3 text-ink-500">暂无事件</td></tr>
              ) : (
                events.map((e) => (
                  <tr key={e.event_id} className="border-t border-ink-800/60">
                    <td className="px-2 py-1.5 font-mono text-ink-400">{e.event_id}</td>
                    <td className="px-2 py-1.5">{e.event_type}</td>
                    <td className="px-2 py-1.5 font-mono">{e.user_id || "—"}</td>
                    <td className="px-2 py-1.5">{e.processed ? "✓" : "✗"}</td>
                    <td className="px-2 py-1.5 text-ink-500">{e.created_at || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
