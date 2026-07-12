"use client";

/**
 * 聚合增强数据卡：伤停 / 阵容 / 实时赔率 / xG / 数据质量。
 */
import { Database, Sigma, Timer, Users } from "lucide-react";
import { DataQualityBadge, DataQualityNoData } from "@/components/DataQualityBadge";
import type { MatchEnrichment } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

export function EnrichmentMatchCard({ data }: { data: MatchEnrichment | null }) {
  const { t, locale } = useLanguage();
  if (!data) {
    return <div className="card p-5 text-sm text-ink-400">暂无增强数据。</div>;
  }
  const { injuries, lineups, live_odds, xg, data_quality } = data;
  const freshnessLabel = (f?: string | null) => {
    if (!f) return t("enrichment.unknown");
    const v = f.toLowerCase();
    if (v === "fresh") return t("enrichment.fresh");
    if (v === "stale") return t("enrichment.stale");
    if (v === "unknown") return t("enrichment.unknown");
    return f;
  };
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-ink-100">增强数据</h2>
        <p className="text-[11px] text-ink-500">
          {data.match_date ? `比赛日期：${data.match_date}` : "未指定比赛日期"} ·{" "}
          {data_quality.providers_used.length > 0
            ? `${t("enrichment.provider")}: ${data_quality.providers_used.join(", ")}`
            : `无 ${t("enrichment.provider")} 数据`}
        </p>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <InjuryBlock team={data.home_team} items={injuries.home_team} />
        <InjuryBlock team={data.away_team} items={injuries.away_team} />
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <LineupSummary team={data.home_team} block={lineups.home_team} />
        <LineupSummary team={data.away_team} block={lineups.away_team} />
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <LiveOddsBlock liveOdds={live_odds} freshnessLabel={freshnessLabel} />
        <XGSummary xg={xg} />
      </div>
      <div className="rounded-md border border-ink-700/40 bg-ink-900/30 px-3 py-2 text-[11.5px] text-ink-300">
        <p className="mb-1 font-semibold text-ink-200">数据质量</p>
        <div className="flex flex-wrap gap-1.5">
          {data_quality.has_injuries ? (
            <DataQualityBadge ok label="伤停可用" />
          ) : (
            <DataQualityNoData label="伤停" />
          )}
          {data_quality.has_lineups ? (
            <DataQualityBadge ok label="阵容可用" />
          ) : (
            <DataQualityNoData label="阵容" />
          )}
          {data_quality.has_live_odds ? (
            <DataQualityBadge ok label="实时赔率" detail={freshnessLabel(data_quality.freshness)} />
          ) : (
            <DataQualityNoData label="实时赔率" />
          )}
          {data_quality.has_xg ? (
            <DataQualityBadge ok label="xG" detail={String(xg?.coverage ?? "")} />
          ) : (
            <DataQualityNoData label="xG" />
          )}
        </div>
        {data_quality.missing_groups.length > 0 ? (
          <p className="mt-1.5 text-rose-300/85">
            缺失数据组：{data_quality.missing_groups.join("、")}
          </p>
        ) : null}
        {data_quality.note ? <p className="mt-1 text-ink-400">{data_quality.note}</p> : null}
      </div>
    </div>
  );
}

function InjuryBlock({ team, items }: { team: string; items: any[] }) {
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3">
      <p className="mb-1.5 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-ink-400">
        <Users className="h-3 w-3" /> 伤停 · {team}
      </p>
      {items.length === 0 ? (
        <p className="text-[11.5px] text-ink-400">未获取到伤停数据。</p>
      ) : (
        <ul className="space-y-1 text-[12px] text-ink-200">
          {items.slice(0, 6).map((it, idx) => (
            <li key={idx} className="flex items-center justify-between gap-2">
              <span>
                {it.player_name}
                {it.is_key_player ? <span className="ml-1 text-amber-300 text-[10.5px]">关键</span> : null}
              </span>
              <span className="text-ink-400 font-mono">
                {it.status} · {it.severity}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function LineupSummary({ team, block }: { team: string; block: any }) {
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3">
      <p className="mb-1.5 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-ink-400">
        <Users className="h-3 w-3" /> 阵容 · {team}
      </p>
      <p className="text-[12px] text-ink-200">
        阵型：<span className="font-mono text-ink-100">{block.formation || "—"}</span>
      </p>
      <p className="mt-1 text-[11.5px] text-ink-400">
        首发 {block.starting?.length || 0} / 替补 {block.substitutes?.length || 0}
        {block.availability === "unavailable" ? " · 暂未公布" : ""}
      </p>
      {block.availability === "unavailable" ? (
        <p className="mt-1 text-[11px] text-rose-300/85">该场比赛阵容暂未公布。</p>
      ) : null}
    </div>
  );
}

function LiveOddsBlock({ liveOdds, freshnessLabel }: { liveOdds: any; freshnessLabel: (f?: string | null) => string }) {
  const { t } = useLanguage();
  const avg = liveOdds?.market_average;
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3">
      <p className="mb-1.5 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-ink-400">
        <Timer className="h-3 w-3" /> 实时赔率（市场均值）
      </p>
      {avg?.home_odds ? (
        <div className="text-[12px] text-ink-200 font-mono">
          主 {avg.home_odds?.toFixed(2)} · 平 {avg.draw_odds?.toFixed(2)} · 客 {avg.away_odds?.toFixed(2)}
        </div>
      ) : (
        <p className="text-[11.5px] text-ink-400">未获取到实时赔率。</p>
      )}
      <p className="mt-1 text-[10.5px] text-ink-500">
        {t("enrichment.freshness")}：{freshnessLabel(liveOdds?.freshness)} · {t("enrichment.lastUpdate")}：{liveOdds?.last_updated || "—"}
      </p>
    </div>
  );
}

function XGSummary({ xg }: { xg: any }) {
  if (!xg || xg.availability === "unavailable") {
    return (
      <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3">
        <p className="mb-1.5 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-ink-400">
          <Sigma className="h-3 w-3" /> xG
        </p>
        <p className="text-[11.5px] text-ink-400">未获取到 xG 数据。</p>
      </div>
    );
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 p-3">
      <p className="mb-1.5 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-ink-400">
        <Sigma className="h-3 w-3" /> xG（近期均值）
      </p>
      <div className="text-[12px] text-ink-200 font-mono">
        主 {xg.home_recent_xg_for?.toFixed(2) ?? "—"} · 客 {xg.away_recent_xg_for?.toFixed(2) ?? "—"}
      </div>
      <p className="mt-1 text-[10.5px] text-ink-500">
        样本：{xg.sample_size} · 覆盖率：{((xg.coverage ?? 0) * 100).toFixed(0)}% · {xg.note || ""}
      </p>
    </div>
  );
}
