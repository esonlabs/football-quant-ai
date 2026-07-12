"use client";

/**
 * 市场隐含概率展示卡 (Phase 6)。
 * 展示：原始赔率 → 隐含概率、归一化隐含概率、overround、market margin。
 * 若 overround > 12% 给出"高水位"警告。
 */
import { AlertTriangle, Sigma } from "lucide-react";
import type { ImpliedProbabilities, MarketOdds } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

function fmtPct(v: number | null | undefined, digits: number = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

function fmtOdds(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return v.toFixed(digits);
}

export function ImpliedProbabilityCard({
  marketOdds,
  implied,
}: {
  marketOdds: MarketOdds | null;
  implied: ImpliedProbabilities | null;
}) {
  const { t } = useLanguage();
  if (!marketOdds) {
    return (
      <div className="card p-5 text-sm text-ink-400 border-ink-700/60 bg-ink-850/50">
        暂无市场赔率数据。
      </div>
    );
  }
  const overround = implied?.overround ?? null;
  const highMargin = overround !== null && overround > 0.12;
  const lowMargin = overround !== null && overround < 0.005;
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-ink-100">{t("implied.title")}</h2>
        <p className="text-[11px] text-ink-500">{t("oddsRisk.body")}</p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <OutcomeTile
          label={t("implied.home")}
          odds={marketOdds.home}
          raw={implied?.raw?.home ?? null}
          normalized={implied?.normalized?.home ?? null}
          color="home"
        />
        <OutcomeTile
          label={t("implied.draw")}
          odds={marketOdds.draw}
          raw={implied?.raw?.draw ?? null}
          normalized={implied?.normalized?.draw ?? null}
          color="draw"
        />
        <OutcomeTile
          label={t("implied.away")}
          odds={marketOdds.away}
          raw={implied?.raw?.away ?? null}
          normalized={implied?.normalized?.away ?? null}
          color="away"
        />
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Stat label={`${t("implied.overround")}（市场抽水）`} value={overround === null ? "—" : fmtPct(overround, 2)} />
        <Stat label={t("backtest.marketMargin")} value={implied?.market_margin ?? "—"} />
        <Stat label={t("backtest.waterLevel")} value={implied?.overround_status ?? "—"} />
      </div>
      {highMargin ? (
        <div className="rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-[11.5px] text-amber-200 flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 mt-0.5" aria-hidden />
          <span>
            当前市场水位偏高（{overround !== null ? fmtPct(overround, 2) : "—"} &gt; 12%），分析风险增加。
          </span>
        </div>
      ) : null}
      {lowMargin ? (
        <div className="rounded-md border border-emerald-500/30 bg-emerald-500/5 px-3 py-2 text-[11.5px] text-emerald-200 flex items-start gap-2">
          <Sigma className="h-4 w-4 mt-0.5" aria-hidden />
          <span>当前市场水位偏低（&lt; 0.5%），可能是低水盘口（Pinnacle 等）。</span>
        </div>
      ) : null}
    </div>
  );
}

function OutcomeTile({
  label,
  odds,
  raw,
  normalized,
  color,
}: {
  label: string;
  odds: number | null;
  raw: number | null;
  normalized: number | null;
  color: "home" | "draw" | "away";
}) {
  const colorMap = {
    home: { ring: "border-accent-home/35", text: "text-accent-homeGlow", bg: "bg-accent-home/10" },
    draw: { ring: "border-accent-draw/35", text: "text-accent-drawGlow", bg: "bg-accent-draw/10" },
    away: { ring: "border-accent-away/35", text: "text-accent-awayGlow", bg: "bg-accent-away/10" },
  } as const;
  const c = colorMap[color];
  return (
    <div className={`rounded-lg border ${c.ring} ${c.bg} px-4 py-3`}>
      <p className="text-[10.5px] uppercase tracking-wider text-ink-400">{label}</p>
      <p className={`mt-1 text-2xl font-black font-heading stat-num ${c.text}`}>
        {fmtOdds(odds)}
      </p>
      <p className="mt-1 text-[10.5px] text-ink-400 font-mono">
        原始 {fmtPct(raw, 2)} · 归一化 {fmtPct(normalized, 2)}
      </p>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
      <p className="text-[10.5px] uppercase tracking-wider text-ink-400">{label}</p>
      <p className="text-sm font-mono text-ink-200">{value}</p>
    </div>
  );
}
