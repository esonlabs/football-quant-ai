"use client";

import { Loader2 } from "lucide-react";
import type { UsageBucket } from "@/lib/types";

function formatBucket(b: UsageBucket | undefined, label: string) {
  if (!b) {
    return (
      <div className="card border-ink-700/50 bg-ink-850/40 p-4">
        <p className="label">{label}</p>
        <p className="text-ink-400 text-xs mt-2 flex items-center gap-1">
          <Loader2 className="h-3.5 w-3.5 animate-spin" /> 加载中
        </p>
      </div>
    );
  }
  const isUnlimited = b.limit === 0;
  const pct = isUnlimited ? 100 : b.limit > 0 ? Math.min(100, Math.round((b.used_today / b.limit) * 100)) : 0;
  const tone =
    pct >= 100 ? "bg-rose-500" : pct >= 75 ? "bg-amber-500" : "bg-emerald-500";
  return (
    <div className="card border-ink-700/50 bg-ink-850/40 p-4 space-y-2">
      <div className="flex items-center justify-between">
        <p className="label">{label}</p>
        <p className="text-xs text-ink-400">
          {b.used_today} / {isUnlimited ? "无限" : b.limit}
        </p>
      </div>
      <div className="h-2 rounded-full bg-ink-800 overflow-hidden">
        <div className={`h-full ${tone} transition-all`} style={{ width: `${pct}%` }} />
      </div>
      <p className="text-[11px] text-ink-500">
        {isUnlimited ? "无使用次数限制" : `今日剩余 ${b.remaining}`}
      </p>
    </div>
  );
}

export function UsageLimitCard({ usage }: { usage: { prediction: UsageBucket; odds_analysis: UsageBucket; backtest: UsageBucket } }) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      {formatBucket(usage.prediction, "今日预测")}
      {formatBucket(usage.odds_analysis, "今日赔率分析")}
      {formatBucket(usage.backtest, "今日回测")}
    </div>
  );
}
