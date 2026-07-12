"use client";

import { Activity, AlertCircle, Scale } from "lucide-react";
import type { PredictionResponse, BookmakerOddsComparisonRow } from "@/lib/types";
import { translateName } from "@/lib/i18n/names";
import { useLanguage } from "@/lib/i18n";

interface BookmakerOddsComparisonCardProps {
  prediction: PredictionResponse;
}

const OUTCOMES = [
  { key: "home", label: "主胜" },
  { key: "draw", label: "平局" },
  { key: "away", label: "客胜" },
] as const;

export function BookmakerOddsComparisonCard({ prediction }: BookmakerOddsComparisonCardProps) {
  const { locale } = useLanguage();
  const comparison = prediction.odds_comparison;

  if (!comparison) return null;

  return (
    <div className="card border-ink-700/60 bg-ink-850/55 p-5 shadow-glass space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ink-700/35 pb-3">
        <div className="flex items-start gap-2.5">
          <Scale className="mt-0.5 h-4 w-4 text-accent-homeGlow" aria-hidden />
          <div>
            <h3 className="font-heading text-sm font-bold uppercase tracking-wider text-ink-200">
              博彩公司 1X2 赔率对比
            </h3>
            <p className="mt-1 text-[11px] leading-relaxed text-ink-500">
              {translateName(prediction.home_team, locale)} vs {translateName(prediction.away_team, locale)}
              {prediction.match_date ? ` · ${prediction.match_date}` : ""}
            </p>
          </div>
        </div>
        <span className="rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-1 text-[10px] font-bold text-emerald-300">
          {comparison.refresh_enabled ? "实时刷新已启用" : "仅本地缓存"}
        </span>
      </div>

      {!comparison.available ? (
        <div className="rounded-md border border-amber-500/25 bg-amber-500/5 px-3 py-3 text-[11.5px] leading-relaxed text-amber-200">
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
            <p>
              暂未找到这场比赛的真实博彩公司 1X2 赔率。配置 `THE_ODDS_API_KEY`、`ODDSPAPI_KEY`
              或先同步 MacauSlot 后，这里会自动显示多家公司赔率；系统不会用模拟赔率填充。
            </p>
          </div>
          {comparison.warnings.length ? (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-amber-200/80">
              {comparison.warnings.slice(0, 3).map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs">
            <thead>
              <tr className="border-b border-ink-700/50 text-left text-[10px] uppercase tracking-wider text-ink-500">
                <th className="py-2 pr-3 font-semibold">公司</th>
                {OUTCOMES.map((o) => (
                  <th key={o.key} className="px-3 py-2 text-center font-semibold">
                    {o.label}
                  </th>
                ))}
                <th className="px-3 py-2 text-center font-semibold">水位</th>
                <th className="py-2 pl-3 text-right font-semibold">最大片差</th>
              </tr>
            </thead>
            <tbody>
              {comparison.rows.map((row) => (
                <BookmakerRow key={`${row.provider}-${row.bookmaker}`} row={row} />
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex items-start gap-2 rounded-md border border-ink-700/40 bg-ink-950/30 px-3 py-2 text-[10.5px] leading-relaxed text-ink-500">
        <Activity className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-400" aria-hidden />
        <p>
          {comparison.disclaimer}
          {comparison.sources.length ? ` 数据源：${comparison.sources.join(" / ")}。` : ""}
        </p>
      </div>
    </div>
  );
}

function BookmakerRow({ row }: { row: BookmakerOddsComparisonRow }) {
  const providerLabel = providerName(row.provider);
  return (
    <tr className="border-b border-ink-800/45 last:border-0">
      <td className="py-3 pr-3 align-top">
        <p className="font-semibold text-ink-100">{row.bookmaker}</p>
        <p className="mt-0.5 text-[10px] text-ink-500">{providerLabel}</p>
        {row.odds_timestamp ? (
          <p className="mt-0.5 text-[10px] text-ink-600">{row.odds_timestamp}</p>
        ) : null}
      </td>
      {OUTCOMES.map((o) => (
        <td key={o.key} className="px-3 py-3 text-center align-top">
          <p className="font-mono text-sm font-bold text-ink-100">
            {formatOdds(row[`${o.key}_odds` as keyof BookmakerOddsComparisonRow] as number)}
          </p>
          <p className="mt-0.5 text-[10px] text-ink-500">
            隐含 {formatPct(row.implied_probabilities[o.key])}
          </p>
          <p className={["mt-0.5 text-[10px] font-mono", edgeClass(row.edges[o.key])].join(" ")}>
            {formatSignedPct(row.edges[o.key])}
          </p>
        </td>
      ))}
      <td className="px-3 py-3 text-center align-top">
        <p className={["font-mono text-xs font-bold", overroundClass(row.overround)].join(" ")}>
          {formatSignedPct(row.overround)}
        </p>
      </td>
      <td className="py-3 pl-3 text-right align-top">
        <p className={["font-mono text-xs font-bold", edgeClass(row.best_edge)].join(" ")}>
          {outcomeLabel(row.best_edge_outcome)} {formatSignedPct(row.best_edge)}
        </p>
      </td>
    </tr>
  );
}

function formatOdds(v: number) {
  return Number.isFinite(v) ? v.toFixed(2) : "—";
}

function formatPct(v: number) {
  return Number.isFinite(v) ? `${(v * 100).toFixed(1)}%` : "—";
}

function formatSignedPct(v: number) {
  if (!Number.isFinite(v)) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${(v * 100).toFixed(2)}%`;
}

function edgeClass(v: number) {
  if (v > 0.02) return "text-emerald-400";
  if (v < -0.02) return "text-rose-300";
  return "text-ink-400";
}

function overroundClass(v: number) {
  if (v > 0.08) return "text-amber-300";
  if (v < 0.01) return "text-emerald-400";
  return "text-ink-300";
}

function outcomeLabel(k: string) {
  if (k === "home") return "主胜";
  if (k === "draw") return "平局";
  if (k === "away") return "客胜";
  return k;
}

function providerName(provider: string) {
  return {
    macauslot: "MacauSlot",
    the_odds_api: "The Odds API",
    oddspapi: "OddsPapi",
    matches: "历史数据库",
    aggregate: "聚合均值",
  }[provider] || provider;
}
