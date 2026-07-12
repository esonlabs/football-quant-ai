"use client";

/**
 * 增强数据页工作区（Phase 7）。
 */
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, RefreshCw, Search, Sparkles } from "lucide-react";
import {
  ApiError,
  getCompetitions,
  getEnrichmentReport,
  getMatchEnrichment,
  getOddsProviders,
  getProviders,
} from "@/lib/api";
import type {
  Competition,
  EnrichmentReportResponse,
  MatchEnrichment,
  DataProvidersResponse,
} from "@/lib/types";
import { EnrichmentMatchCard } from "@/components/EnrichmentMatchCard";
import { EnrichmentReportPanel } from "@/components/EnrichmentReportPanel";
import { EnrichmentSyncPanel } from "@/components/EnrichmentSyncPanel";
import { EmptyState } from "@/components/EmptyState";
import { LoadingState } from "@/components/LoadingState";
import { OddsRiskDisclaimer } from "@/components/OddsRiskDisclaimer";

export function EnrichmentWorkspace() {
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [providers, setProviders] = useState<DataProvidersResponse | null>(null);
  const [competition, setCompetition] = useState<string>("Premier League");
  const [homeTeam, setHomeTeam] = useState<string>("");
  const [awayTeam, setAwayTeam] = useState<string>("");
  const [matchDate, setMatchDate] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [enrichment, setEnrichment] = useState<MatchEnrichment | null>(null);
  const [report, setReport] = useState<EnrichmentReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [c, p, r] = await Promise.all([
          getCompetitions(),
          getProviders(),
          getEnrichmentReport(),
        ]);
        if (cancelled) return;
        setCompetitions(c);
        setProviders(p);
        setReport(r);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof ApiError ? e.message : "无法加载");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const loadReport = useCallback(async () => {
    setReportLoading(true);
    try {
      const r = await getEnrichmentReport();
      setReport(r);
    } catch {
      /* noop */
    } finally {
      setReportLoading(false);
    }
  }, []);

  const handleLookup = useCallback(async () => {
    if (!competition || !homeTeam || !awayTeam) return;
    setLoading(true);
    setError(null);
    setEnrichment(null);
    try {
      const r = await getMatchEnrichment({
        competition,
        home_team: homeTeam,
        away_team: awayTeam,
        match_date: matchDate || undefined,
      });
      setEnrichment(r);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "查询增强数据失败");
    } finally {
      setLoading(false);
    }
  }, [competition, homeTeam, awayTeam, matchDate]);

  return (
    <div className="space-y-5">
      {providers?.free_mode_only ? (
        <div className="card border-amber-500/30 bg-amber-500/5 px-4 py-3 text-[11.5px] text-amber-200/85">
          <p className="font-semibold">当前处于免费公开数据模式</p>
          <p className="mt-1 text-amber-200/75">
            未配置 API Key 或未启用付费数据源。系统仅使用免费公开数据 + 手动 CSV。
          </p>
        </div>
      ) : null}
      <section className="card border-ink-700/60 bg-ink-850/50 p-5 space-y-3">
        <h2 className="font-heading text-base font-bold text-ink-100 flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-accent-homeGlow" /> 查询单场比赛
        </h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <Field label="联赛">
            <select
              value={competition}
              onChange={(e) => setCompetition(e.target.value)}
              className="select"
            >
              {competitions.length === 0 ? <option value="">暂无联赛</option> : null}
              {competitions.map((c) => (
                <option key={c.competition} value={c.competition}>{c.competition}</option>
              ))}
            </select>
          </Field>
          <Field label="主队">
            <input
              value={homeTeam}
              onChange={(e) => setHomeTeam(e.target.value)}
              className="input"
              placeholder="例如 Arsenal"
            />
          </Field>
          <Field label="客队">
            <input
              value={awayTeam}
              onChange={(e) => setAwayTeam(e.target.value)}
              className="input"
              placeholder="例如 Chelsea"
            />
          </Field>
          <Field label="比赛日期">
            <input
              type="date"
              value={matchDate}
              onChange={(e) => setMatchDate(e.target.value)}
              className="input"
            />
          </Field>
        </div>
        <button
          type="button"
          onClick={() => void handleLookup()}
          disabled={loading || !competition || !homeTeam || !awayTeam}
          className="btn-primary inline-flex items-center gap-2"
        >
          {loading ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          <span>{loading ? "查询中..." : "查询增强数据"}</span>
        </button>
      </section>
      {error ? (
        <div className="card border-rose-500/30 bg-rose-500/5 px-4 py-3 text-sm text-rose-300 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 mt-0.5" aria-hidden />
          <p>{error}</p>
        </div>
      ) : null}
      {enrichment ? <EnrichmentMatchCard data={enrichment} /> : null}
      {providers ? (
        <EnrichmentSyncPanel
          providers={providers}
          onSynced={() => {
            void loadReport();
            void handleLookup();
          }}
        />
      ) : null}
      {report ? (
        <EnrichmentReportPanel markdown={report.report_markdown} disclaimer={report.disclaimer} />
      ) : reportLoading ? (
        <div className="card border-ink-700/60 bg-ink-850/50 px-4 py-3">
          <LoadingState label="正在加载增强数据报告..." />
        </div>
      ) : (
        <EmptyState
          icon={<Sparkles className="h-5 w-5" aria-hidden />}
          title="尚未生成增强数据报告"
          description={
            <p>
              尚未运行 <code className="text-ink-200">run_enrichment_pipeline.py</code>。
              <br />
              本页面用于查询单场比赛的伤停 / 阵容 / 实时赔率 / xG 增强数据。
            </p>
          }
        />
      )}
      <OddsRiskDisclaimer />
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <p className="label text-ink-300">{label}</p>
      {children}
    </div>
  );
}
