"use client";

/**
 * 通用数据质量徽章：用于伤停 / 阵容 / xG / 实时赔率的状态展示。
 */
import { CheckCircle2, CircleSlash, HelpCircle, XCircle } from "lucide-react";

export function DataQualityBadge({
  ok,
  label,
  detail,
}: {
  ok: boolean;
  label: string;
  detail?: string;
}) {
  const Icon = ok ? CheckCircle2 : label.includes("未") ? HelpCircle : XCircle;
  return (
    <div
      className={[
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-semibold",
        ok
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : "border-amber-500/30 bg-amber-500/10 text-amber-300",
      ].join(" ")}
    >
      <Icon className="h-3 w-3" aria-hidden />
      <span>{label}</span>
      {detail ? <span className="text-ink-400 font-normal">· {detail}</span> : null}
    </div>
  );
}

export function DataQualityNoData({ label }: { label: string }) {
  return (
    <div className="inline-flex items-center gap-1.5 rounded-md border border-ink-700/50 bg-ink-900/40 px-2 py-0.5 text-[11px] text-ink-400">
      <CircleSlash className="h-3 w-3" aria-hidden />
      <span>{label}：未获取</span>
    </div>
  );
}
