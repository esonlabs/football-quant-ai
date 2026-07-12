"use client";

/**
 * EV 表格：展示主胜 / 平局 / 客胜三个方向的模型概率、
 * 归一化隐含概率、edge、赔率、EV、信号。
 */
import type { EVResult, ModelOutcomeProb } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

const LABEL = { home: "主胜", draw: "平局", away: "客胜" } as const;
const COLOR = {
  home: "text-accent-homeGlow",
  draw: "text-accent-drawGlow",
  away: "text-accent-awayGlow",
} as const;

function fmtPct(v: number | null | undefined, digits: number = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}
function fmtPctSigned(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${(v * 100).toFixed(digits)}%`;
}
function fmtFloatSigned(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${(v * 100).toFixed(digits)}%`;
}

export function EVTable({
  ev,
  modelProbabilities,
}: {
  ev: Record<"home" | "draw" | "away", EVResult>;
  modelProbabilities: { home: number | null; draw: number | null; away: number | null };
}) {
  const { t } = useLanguage();
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="border-b border-ink-700/50 px-5 py-3">
        <h2 className="font-heading text-base font-bold text-ink-100">{t("evTable.title")}</h2>
        <p className="text-[11px] text-ink-400 mt-0.5 leading-relaxed">
          {t("evTable.edge")} = {t("evTable.modelProb")} − {t("implied.fair")}; {t("evTable.ev")} = {t("evTable.modelProb")} × {t("evTable.marketOdds")} − 1。
          {t("evTable.ev")} &gt; 0 仅代表“理论上长期不亏损”，**绝不**等同于任何保证性结论。
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-xs">
          <thead className="bg-ink-900/50 text-ink-400">
            <tr>
              <th className="px-4 py-2.5 text-left font-semibold tracking-wide">{t("evTable.side")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("evTable.modelProb")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("implied.title")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("evTable.edge")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("evTable.marketOdds")}</th>
              <th className="px-4 py-2.5 text-right font-semibold">{t("evTable.ev")}</th>
              <th className="px-4 py-2.5 text-center font-semibold">{t("evTable.signal")}</th>
            </tr>
          </thead>
          <tbody>
            {(["home", "draw", "away"] as const).map((outcome) => {
              const r = ev[outcome];
              const prob = modelProbabilities[outcome];
              return (
                <tr
                  key={outcome}
                  className="border-t border-ink-700/30 hover:bg-ink-800/30 transition-colors"
                >
                  <td className={`px-4 py-2.5 text-sm font-semibold ${COLOR[outcome]}`}>
                    {LABEL[outcome]}
                  </td>
                  <td className="px-4 py-2.5 text-right text-ink-200 font-mono">
                    {fmtPct(prob ?? null)}
                  </td>
                  <td className="px-4 py-2.5 text-right text-ink-300 font-mono">
                    {fmtPct(r?.implied_probability ?? null)}
                  </td>
                  <td
                    className={[
                      "px-4 py-2.5 text-right font-mono",
                      r && r.edge !== null && r.edge !== undefined
                        ? r.edge > 0
                          ? "text-emerald-400"
                          : r.edge < 0
                            ? "text-rose-400"
                            : "text-ink-300"
                        : "text-ink-500",
                    ].join(" ")}
                  >
                    {fmtPctSigned(r?.edge ?? null)}
                  </td>
                  <td className="px-4 py-2.5 text-right text-ink-200 font-mono">
                    {r?.market_odds !== null && r?.market_odds !== undefined
                      ? r.market_odds.toFixed(2)
                      : "—"}
                  </td>
                  <td
                    className={[
                      "px-4 py-2.5 text-right font-mono",
                      r && r.is_positive_ev ? "text-emerald-400 font-semibold" : "text-rose-300",
                    ].join(" ")}
                  >
                    {fmtFloatSigned(r?.ev ?? null)}
                  </td>
                  <td className="px-4 py-2.5 text-center">
                    {r && r.is_positive_ev ? (
                      <span className="rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-1.5 py-0.5 text-[10px] font-bold">
                        正 EV
                      </span>
                    ) : (
                      <span className="rounded-full bg-ink-800/60 text-ink-400 border border-ink-700/40 px-1.5 py-0.5 text-[10px] font-bold">
                        非正 EV
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="px-5 py-2.5 text-[10.5px] text-ink-500 leading-relaxed border-t border-ink-700/30">
        “正 EV”仅表示模型概率下长期数学期望不为负，**绝不**代表该赛果会出现。
        本结果仅为数据分析参考，不构成投注建议。
      </p>
    </div>
  );
}
