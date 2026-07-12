"use client";

/**
 * 价值信号识别卡 (Phase 6)。
 * 展示：best_value_outcome、signal_level、reason、warnings。
 * 绝不写成"投注推荐"。
 */
import { AlertTriangle, Award, ShieldCheck } from "lucide-react";
import type { ValueSignal, ValueSignalLevel } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

const SIGNAL_LABEL: Record<ValueSignalLevel, string> = {
  no_signal: "暂无明显价值信号",
  weak_signal: "弱信号",
  moderate_signal: "中等信号",
  strong_signal: "较强信号",
  avoid: "建议回避分析",
};

const SIGNAL_TONE: Record<ValueSignalLevel, string> = {
  no_signal: "bg-ink-800/60 text-ink-300 border border-ink-700/45",
  weak_signal: "bg-amber-500/10 text-amber-200 border border-amber-500/30",
  moderate_signal: "bg-indigo-500/10 text-indigo-200 border border-indigo-500/30",
  strong_signal: "bg-emerald-500/10 text-emerald-200 border border-emerald-500/30",
  avoid: "bg-rose-500/10 text-rose-200 border border-rose-500/30",
};

const OUTCOME_CN = { H: "主胜", D: "平局", A: "客胜" } as const;

export function ValueSignalCard({ signal }: { signal: ValueSignal | null }) {
  const { t } = useLanguage();
  if (!signal) {
    return (
      <div className="card p-5 text-sm text-ink-400 border-ink-700/60 bg-ink-850/50">
        暂无价值信号数据。
      </div>
    );
  }
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Award className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <h2 className="font-heading text-base font-bold text-ink-100">{t("valueSignal.title")}</h2>
        </div>
        <span
          className={[
            "rounded-full px-2.5 py-1 text-[11px] font-bold tracking-wider",
            SIGNAL_TONE[signal.signal_level] || SIGNAL_TONE.no_signal,
          ].join(" ")}
        >
          {SIGNAL_LABEL[signal.signal_level] || signal.signal_level}
        </span>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
          <p className="text-[10.5px] uppercase tracking-wider text-ink-400">最佳 EV 方向</p>
          <p className="mt-1 text-base font-semibold text-ink-100">
            {signal.best_value_outcome
              ? `${OUTCOME_CN[signal.best_value_outcome]}（${signal.best_value_outcome}）`
              : "—"}
          </p>
        </div>
        <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
          <p className="text-[10.5px] uppercase tracking-wider text-ink-400">说明</p>
          <p className="mt-1 text-[12.5px] text-ink-200 leading-relaxed">
            {signal.reason || "—"}
          </p>
        </div>
      </div>
      {signal.warnings && signal.warnings.length > 0 ? (
        <div className="space-y-1.5">
          <p className="text-[10.5px] uppercase tracking-wider text-ink-400">风险提示</p>
          <ul className="space-y-1">
            {signal.warnings.map((w, idx) => (
              <li
                key={idx}
                className="rounded-md border border-ink-700/40 bg-ink-900/30 px-3 py-1.5 text-[11.5px] text-ink-300 flex items-start gap-2"
              >
                <AlertTriangle className="h-3.5 w-3.5 mt-0.5 flex-shrink-0 text-amber-400" aria-hidden />
                <span>{w}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="rounded-md border border-emerald-500/25 bg-emerald-500/5 px-3 py-2 text-[11px] text-emerald-200/85 flex items-start gap-2">
        <ShieldCheck className="h-4 w-4 mt-0.5" aria-hidden />
        <p>
          本信号是“理论量化研究”产物，**不构成投注建议**。本系统不提供任何保证性结果。
        </p>
      </div>
    </div>
  );
}
