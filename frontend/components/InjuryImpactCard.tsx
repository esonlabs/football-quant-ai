"use client";

/**
 * 预测页 / 赔率页使用的轻量级子组件：分别展示伤停 / 阵容 / xG / 实时赔率。
 */
import { DataQualityBadge, DataQualityNoData } from "@/components/DataQualityBadge";
import type {
  EnrichmentAdjustmentFE,
  EnrichmentQualityFE,
  EnrichmentSummaryFE,
  InjuryItem,
  LineupBlock,
  LiveOddsEntry,
} from "@/lib/types";

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function InjuryImpactCard({ summary }: { summary: EnrichmentSummaryFE | null }) {
  if (!summary || !summary.has_injuries) {
    return <NoDataCard title="伤停影响" detail="未获取到伤停数据" />;
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">伤停影响</p>
      <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-200">
        <span>主队：{summary.home_injury_count ?? 0} 人伤停，关键 {summary.home_key_player_out_count ?? 0} 人</span>
        <span>客队：{summary.away_injury_count ?? 0} 人伤停，关键 {summary.away_key_player_out_count ?? 0} 人</span>
      </div>
      <p className="text-[10.5px] text-ink-500">系统不会伪造伤停信息，仅以数据库与第三方 API 实际数据为准。</p>
    </div>
  );
}

export function LineupCard({ summary }: { summary: EnrichmentSummaryFE | null }) {
  if (!summary || !summary.has_lineups) {
    return <NoDataCard title="阵容可用性" detail="未获取到阵容数据" />;
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">阵容可用性</p>
      <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-200 font-mono">
        <span>主：{summary.home_formation || "—"}</span>
        <span>客：{summary.away_formation || "—"}</span>
      </div>
      <p className="text-[10.5px] text-ink-500">未公布时不会捏造球员评分，仅展示阵型可用性。</p>
    </div>
  );
}

export function XGCard({ summary }: { summary: EnrichmentSummaryFE | null }) {
  if (!summary || !summary.has_xg) {
    return <NoDataCard title="xG 增强" detail="未获取到 xG 数据" />;
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">xG 增强（近期均值）</p>
      <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-200 font-mono">
        <span>主：{summary.home_recent_xg_for !== null ? summary.home_recent_xg_for?.toFixed(2) : "—"}</span>
        <span>客：{summary.away_recent_xg_for !== null ? summary.away_recent_xg_for?.toFixed(2) : "—"}</span>
      </div>
      <p className="text-[10.5px] text-ink-500">未获取到 xG 时不会用进球数伪装。</p>
    </div>
  );
}

export function LiveOddsCard({ summary, items }: { summary: EnrichmentSummaryFE | null; items?: LiveOddsEntry[] }) {
  if (!summary || !summary.has_live_odds) {
    return <NoDataCard title="实时赔率市场信号" detail="未获取到实时赔率" />;
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">实时赔率市场信号</p>
      <div className="grid grid-cols-3 gap-2 text-[12px] text-ink-200 font-mono">
        <span>主：{fmtPct(summary.live_market_home_probability)}</span>
        <span>平：{fmtPct(summary.live_market_draw_probability)}</span>
        <span>客：{fmtPct(summary.live_market_away_probability)}</span>
      </div>
      {items && items.length > 0 ? (
        <p className="text-[10.5px] text-ink-500">
          来源 {items[0].bookmaker} · odds_timestamp: {items[0].odds_timestamp || "—"}
        </p>
      ) : null}
    </div>
  );
}

export function EnrichmentAdjustmentCard({ adj, quality }: { adj: EnrichmentAdjustmentFE | null; quality: EnrichmentQualityFE | null }) {
  if (!adj) return null;
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">增强修正（≤ 4%）</p>
      <div className="grid grid-cols-3 gap-2 text-[11.5px] text-ink-200 font-mono">
        <span>主 {fmtPct(adj.before_enrichment.home_win, 2)} → {fmtPct(adj.after_enrichment.home_win, 2)}</span>
        <span>平 {fmtPct(adj.before_enrichment.draw, 2)} → {fmtPct(adj.after_enrichment.draw, 2)}</span>
        <span>客 {fmtPct(adj.before_enrichment.away_win, 2)} → {fmtPct(adj.after_enrichment.away_win, 2)}</span>
      </div>
      <p className="text-[10.5px] text-ink-500">
        最大位移：{fmtPct(adj.max_enhancement_probability_shift, 1)} ·{" "}
        score = {adj.adjustment_score === null ? "—" : adj.adjustment_score.toFixed(3)} ·{" "}
        {quality ? `缺失：${quality.missing_groups.join("、") || "—"}` : ""}
      </p>
      {adj.adjustment_reason ? <p className="text-[10.5px] text-ink-400 leading-relaxed">{adj.adjustment_reason}</p> : null}
    </div>
  );
}

function NoDataCard({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3 space-y-1.5">
      <p className="text-[11px] uppercase tracking-wider text-ink-400">{title}</p>
      <DataQualityNoData label={detail} />
    </div>
  );
}
