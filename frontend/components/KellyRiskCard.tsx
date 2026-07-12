"use client";

/**
 * Kelly 理论资金暴露参考 (Phase 6)。
 * 展示 raw Kelly / fractional Kelly / capped fraction / 风险等级。
 * 绝不写成"投注建议"或"下注金额"。
 */
import { ShieldAlert, Sigma, TrendingDown, TrendingUp } from "lucide-react";
import type { KellyResult } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

const LABEL = { home: "主胜", draw: "平局", away: "客胜" } as const;
const COLOR = {
  home: "text-accent-homeGlow",
  draw: "text-accent-drawGlow",
  away: "text-accent-awayGlow",
} as const;
const RISK_TONE: Record<string, string> = {
  none: "bg-ink-800/40 text-ink-400 border border-ink-700/40",
  low: "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30",
  medium: "bg-amber-500/10 text-amber-300 border border-amber-500/30",
  high: "bg-orange-500/10 text-orange-300 border border-orange-500/30",
  avoid: "bg-rose-500/10 text-rose-300 border border-rose-500/30",
};
const RISK_CN: Record<string, string> = {
  none: "无",
  low: "低",
  medium: "中",
  high: "高",
  avoid: "回避分析",
};

function fmtPct(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function KellyRiskCard({
  kelly,
}: {
  kelly: Record<"home" | "draw" | "away", KellyResult>;
}) {
  const { t } = useLanguage();
  const best = (["home", "draw", "away"] as const)
    .map((k) => ({ k, capped: kelly[k]?.capped_fraction ?? 0, level: kelly[k]?.risk_level ?? "none" }))
    .sort((a, b) => b.capped - a.capped)[0];
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-ink-100">{t("kelly.title")}</h2>
        <p className="text-[10.5px] text-ink-500">1/4 {t("kelly.full")} + 2% {t("common.cancel") === "Cancel" ? "cap (adjustable)" : "上限（可调）"}</p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {(["home", "draw", "away"] as const).map((outcome) => {
          const k = kelly[outcome];
          return (
            <div
              key={outcome}
              className={[
                "rounded-lg border px-4 py-3",
                COLOR[outcome].includes("homeGlow")
                  ? "border-accent-home/25 bg-accent-home/5"
                  : COLOR[outcome].includes("drawGlow")
                    ? "border-accent-draw/25 bg-accent-draw/5"
                    : "border-accent-away/25 bg-accent-away/5",
              ].join(" ")}
            >
              <div className="flex items-center justify-between">
                <p className="text-[10.5px] uppercase tracking-wider text-ink-400">
                  {LABEL[outcome]}
                </p>
                <span className={["rounded-full px-1.5 py-0.5 text-[9.5px] font-bold", RISK_TONE[k.risk_level] || RISK_TONE.none].join(" ")}>
                  {RISK_CN[k.risk_level] || k.risk_level}
                </span>
              </div>
              <p className={`mt-1 text-2xl font-black font-heading stat-num ${COLOR[outcome]}`}>
                {k.exposure_percent}
              </p>
              <p className="mt-1 text-[10.5px] text-ink-400 font-mono">
                raw {fmtPct(k.raw_kelly, 3)} · 分 Kelly {fmtPct(k.fractional_kelly, 3)}
              </p>
              {k.note ? (
                <p className="mt-1.5 text-[10.5px] text-ink-500 leading-relaxed">{k.note}</p>
              ) : null}
            </div>
          );
        })}
      </div>
      {best && best.capped > 0 ? (
        <div className="rounded-md border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-[11.5px] text-emerald-200/85 flex items-center gap-2">
          {best.level === "low" ? (
            <TrendingUp className="h-4 w-4" />
          ) : best.level === "high" ? (
            <Sigma className="h-4 w-4" />
          ) : (
            <TrendingDown className="h-4 w-4" />
          )}
          <span>
            当前 EV 为正的方向中，{LABEL[best.k]} 的理论资金暴露最大（{fmtPct(best.capped, 2)}，风险等级：{RISK_CN[best.level] || best.level}）。
            该数字仅是 Kelly 公式的输出，**绝不**构成任何实操建议。
          </span>
        </div>
      ) : null}
      <div className="rounded-md border border-rose-500/25 bg-rose-500/5 px-3 py-2 text-[11px] text-rose-200/85 flex items-start gap-2">
        <ShieldAlert className="h-4 w-4 mt-0.5" aria-hidden />
        <div>
          <p className="font-bold">风险与免责</p>
          <p className="mt-0.5 leading-relaxed">
            Kelly 仅用于理论资金暴露研究，不构成投注建议。本系统不提供任何保证性结果。
            历史回测结果不代表未来表现。请将本输出视为数学模型的参考结果，**不作为任何保证性决策依据**。
          </p>
        </div>
      </div>
    </div>
  );
}
