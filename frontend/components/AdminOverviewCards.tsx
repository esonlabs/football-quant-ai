/**
 * 管理后台 - 总览卡片组（占位：实际由 app/admin/page.tsx 直接实现）。
 */
export function AdminOverviewCards(props: {
  users: { total: number; free: number; pro: number; admin: number };
  usageToday: { predictions: number; odds_analyses: number; backtests: number; report_exports: number };
  billing: { active_subscriptions: number; monthly_recurring_revenue: number };
  providers: { api_calls_today: number; estimated_cost_today: number };
}) {
  const items = [
    { label: "用户总数", value: props.users.total, hint: `free ${props.users.free} · pro ${props.users.pro} · admin ${props.users.admin}` },
    { label: "活跃订阅", value: props.billing.active_subscriptions, hint: `MRR $${props.billing.monthly_recurring_revenue}` },
    { label: "今日预测", value: props.usageToday.predictions },
    { label: "今日赔率分析", value: props.usageToday.odds_analyses },
    { label: "今日回测", value: props.usageToday.backtests },
    { label: "今日报告导出", value: props.usageToday.report_exports },
    { label: "Provider 调用 (今日)", value: props.providers.api_calls_today, hint: `估算成本 $${props.providers.estimated_cost_today}` },
  ];
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {items.map((it) => (
        <div key={it.label} className="card border-ink-700/50 bg-ink-850/40 p-4 space-y-1">
          <p className="label">{it.label}</p>
          <p className="text-2xl font-bold text-ink-100">{it.value}</p>
          {it.hint ? <p className="text-[11px] text-ink-500">{it.hint}</p> : null}
        </div>
      ))}
    </div>
  );
}
