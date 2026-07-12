"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { ApiError, getAdminOverview } from "@/lib/api";
import { AdminGuard } from "@/components/AdminGuard";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import type { AdminOverview } from "@/lib/types";

export default function AdminOverviewPage() {
  return (
    <AdminGuard>
      <OverviewBody />
    </AdminGuard>
  );
}

function Stat({ label, value, hint, accent }: { label: string; value: any; hint?: string; accent?: "home" | "draw" | "away" | "good" | "warn" }) {
  const accentClass =
    accent === "good" ? "text-emerald-300"
    : accent === "warn" ? "text-amber-300"
    : accent === "draw" ? "text-amber-300"
    : accent === "away" ? "text-rose-300"
    : accent === "home" ? "text-indigo-300"
    : "text-ink-100";
  return (
    <div className="card border-ink-700/50 bg-ink-850/40 p-4 space-y-1">
      <p className="label">{label}</p>
      <p className={`text-2xl font-bold ${accentClass}`}>{value}</p>
      {hint ? <p className="text-[11px] text-ink-500">{hint}</p> : null}
    </div>
  );
}

function OverviewBody() {
  const [data, setData] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        setData(await getAdminOverview());
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "无法读取");
      }
    })();
  }, []);

  if (error)
    return <div className="card border-rose-500/30 bg-rose-500/5 p-6 text-rose-300 text-sm">{error}</div>;
  if (!data)
    return (
      <div className="card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300">
        <Loader2 className="h-4 w-4 animate-spin" /> 读取管理总览中...
      </div>
    );

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold text-ink-100">管理总览</h1>
        <p className="text-sm text-ink-400">用户、订阅、当日使用量与 Provider 成本估算。生成于 {data.generated_at}。</p>
      </header>

      <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="用户总数" value={data.users.total} hint={`免费 ${data.users.free} · Pro ${data.users.pro} · 管理员 ${data.users.admin}`} accent="home" />
        <Stat label="活跃订阅" value={data.billing.active_subscriptions} hint={`MRR $${data.billing.monthly_recurring_revenue}`} accent="good" />
        <Stat label="今日预测" value={data.usage_today.predictions} />
        <Stat label="今日赔率分析" value={data.usage_today.odds_analyses} />
        <Stat label="今日回测" value={data.usage_today.backtests} />
        <Stat label="今日报告导出" value={data.usage_today.report_exports} />
        <Stat label="Provider 调用 (今日)" value={data.providers.api_calls_today} hint={`估算成本 $${data.providers.estimated_cost_today}`} accent="warn" />
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card border-ink-700/50 bg-ink-850/40 p-5 space-y-2">
          <h3 className="font-heading text-sm font-bold text-ink-100">快速入口</h3>
          <div className="flex flex-wrap gap-2">
            <Link href="/admin/users" className="btn-ghost">用户管理</Link>
            <Link href="/admin/billing" className="btn-ghost">订阅与计费事件</Link>
            <Link href="/admin/usage" className="btn-ghost">使用量统计</Link>
          </div>
        </div>
        <div className="card border-ink-700/50 bg-ink-850/40 p-5 space-y-2">
          <h3 className="font-heading text-sm font-bold text-ink-100">合规原则</h3>
          <p className="text-xs text-ink-400 leading-relaxed">
            本系统所有结果仅作为数据分析参考，不构成投注建议。
            任何对外宣传中出现“稳赚 / 必中 / 跟单”等诱导性文案均与本系统无关。
          </p>
        </div>
      </section>

      <RiskDisclaimer />
    </div>
  );
}
