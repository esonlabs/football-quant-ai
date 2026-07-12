"use client";

/**
 * 单一数据源的状态卡。
 */
import { Loader2, ShieldCheck, ShieldOff } from "lucide-react";
import type { ProviderInfo } from "@/lib/types";

function capText(caps: string[]): string {
  return caps.length > 4 ? `${caps.slice(0, 4).join("、")}…` : caps.join("、");
}

export function ProviderStatusCard({ provider, busy, onTest }: {
  provider: ProviderInfo;
  busy: boolean;
  onTest: () => void;
}) {
  const tone = !provider.configured
    ? "border-ink-700/50 bg-ink-900/40"
    : provider.enabled
      ? "border-emerald-500/30 bg-emerald-500/5"
      : "border-amber-500/30 bg-amber-500/5";
  const Icon = provider.enabled ? ShieldCheck : ShieldOff;
  return (
    <div className={`rounded-lg border p-4 ${tone}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Icon className="h-4 w-4 text-ink-300" aria-hidden />
            <p className="text-sm font-bold text-ink-100">{provider.provider}</p>
            {provider.is_paid ? (
              <span className="rounded-full bg-indigo-500/10 text-indigo-300 border border-indigo-500/30 px-1.5 py-0.5 text-[9.5px] font-bold">
                付费
              </span>
            ) : (
              <span className="rounded-full bg-ink-800/60 text-ink-400 border border-ink-700/40 px-1.5 py-0.5 text-[9.5px] font-bold">
                免费
              </span>
            )}
          </div>
          <p className="text-[10.5px] text-ink-400">
            {provider.configured ? "已配置 API Key" : "未配置 API Key"} · {provider.enabled ? "已启用" : "未启用"}
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={onTest}
          className="btn-secondary text-[11px] inline-flex items-center gap-1.5"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
          <span>测试</span>
        </button>
      </div>
      <div className="mt-3 grid grid-cols-1 gap-2 text-[11px]">
        <Row label="支持能力" value={capText(provider.capabilities)} />
        <Row label="今日调用" value={`${provider.rate_limit.used_today} / ${provider.rate_limit.daily_limit}`} />
        {provider.note ? <Row label="备注" value={provider.note} /> : null}
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2">
      <span className="text-ink-500">{label}</span>
      <span className="text-ink-300 text-right font-mono">{value}</span>
    </div>
  );
}
