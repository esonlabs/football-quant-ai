"use client";

/**
 * 赔率价值分析工作区 (Phase 6)。
 *
 * - 表单（OddsInputPanel）→ 提交 → 拉取 /api/odds/analyze
 * - 展示：ImpliedProbabilityCard / EVTable / KellyRiskCard / ValueSignalCard
 * - 也可加载最近的赔率价值回测报告
 */
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ChevronRight, FlaskConical, RefreshCw } from "lucide-react";
import {
  ApiError,
  analyzeOddsValue,
  getMatchOdds,
  getValueReport,
} from "@/lib/api";
import type {
  MarketOdds,
  OddsAnalyzeRequest,
  OddsAnalyzeResponse,
  ValueReportResponse,
} from "@/lib/types";
import { OddsInputPanel } from "@/components/OddsInputPanel";
import { ImpliedProbabilityCard } from "@/components/ImpliedProbabilityCard";
import { EVTable } from "@/components/EVTable";
import { KellyRiskCard } from "@/components/KellyRiskCard";
import { ValueSignalCard } from "@/components/ValueSignalCard";
import { OddsRiskDisclaimer } from "@/components/OddsRiskDisclaimer";
import { ValueReportPanel } from "@/components/ValueReportPanel";
import { LoadingState } from "@/components/LoadingState";
import { EmptyState } from "@/components/EmptyState";
import { useLanguage } from "@/lib/i18n";

interface DbLookupState {
  state: "idle" | "loading" | "found" | "missing";
  message?: string;
  odds?: MarketOdds;
}

const INITIAL_DB: DbLookupState = { state: "idle" };

export function OddsWorkspace() {
  const { t } = useLanguage();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OddsAnalyzeResponse | null>(null);
  const [dbLookup, setDbLookup] = useState<DbLookupState>(INITIAL_DB);
  const [report, setReport] = useState<ValueReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(false);

  const loadReport = useCallback(async () => {
    setReportLoading(true);
    try {
      const r = await getValueReport();
      setReport(r);
    } catch (e) {
      // Non-fatal: report is optional
      console.warn("Failed to load value report:", e);
    } finally {
      setReportLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadReport();
  }, [loadReport]);

  const handleSubmit = useCallback(
    async (payload: OddsAnalyzeRequest) => {
      setSubmitting(true);
      setError(null);
      setResult(null);
      try {
        const r = await analyzeOddsValue(payload);
        setResult(r);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : t("oddsWorkspace.fetchError"));
      } finally {
        setSubmitting(false);
      }
    },
    [t],
  );

  const handleLoadFromDb = useCallback(
    async (params: { competition: string; home_team: string; away_team: string; match_date: string; odds_provider?: string }) => {
      setDbLookup({ state: "loading" });
      try {
        const r = await getMatchOdds({
          competition: params.competition,
          home_team: params.home_team,
          away_team: params.away_team,
          match_date: params.match_date || undefined,
          odds_provider: params.odds_provider || "market_average",
        });
        if (!r.found) {
          setDbLookup({
            state: "missing",
            message: r.note || t("oddsWorkspace.dbMissing"),
          });
          return;
        }
        const mo = r.market_odds;
        if (mo.home === null || mo.draw === null || mo.away === null) {
          setDbLookup({
            state: "missing",
            message:
              r.note || t("oddsWorkspace.dbIncomplete", { fields: r.missing_fields.join(", ") }),
          });
          return;
        }
        setDbLookup({
          state: "found",
          message: t("oddsWorkspace.dbFound"),
          odds: mo,
        });
      } catch (e) {
        setDbLookup({
          state: "missing",
          message: e instanceof ApiError ? e.message : t("oddsWorkspace.dbQueryError"),
        });
      }
    },
    [t],
  );

  return (
    <div className="space-y-5">
      <OddsInputPanel
        submitting={submitting}
        onSubmit={handleSubmit}
        onLoadFromDb={handleLoadFromDb}
        dbLookup={dbLookup}
      />

      {error ? (
        <div className="card border-rose-500/30 bg-rose-500/5 px-4 py-3 text-sm text-rose-300 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 mt-0.5" aria-hidden />
          <div>
            <p className="font-semibold">{t("oddsWorkspace.failedTitle")}</p>
            <p className="mt-0.5 text-[12px] leading-relaxed">{error}</p>
          </div>
        </div>
      ) : null}

      {submitting ? (
        <div className="card border-ink-700/60 bg-ink-850/50 px-4 py-3">
          <LoadingState label={t("oddsWorkspace.submittingHint")} />
        </div>
      ) : null}

      {result ? (
        <div className="space-y-4">
          {!result.odds_available ? (
            <div className="card border-amber-500/30 bg-amber-500/5 p-5 text-sm text-amber-200">
              <p className="font-semibold">{t("oddsWorkspace.missingOdds")}</p>
              <p className="mt-1.5 leading-relaxed text-[12.5px]">
                {result.value_signal?.reason || t("oddsWorkspace.missingOddsHint")}
              </p>
              {result.warnings && result.warnings.length > 0 ? (
                <ul className="mt-2 list-disc pl-5 text-[12px] text-amber-200/85">
                  {result.warnings.map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              ) : null}
            </div>
          ) : (
            <>
              <ImpliedProbabilityCard
                marketOdds={result.market_odds}
                implied={result.implied_probabilities}
              />
              <EVTable ev={result.ev} modelProbabilities={result.model_probabilities} />
              <KellyRiskCard kelly={result.kelly} />
              {result.value_signal ? <ValueSignalCard signal={result.value_signal} /> : null}
              {result.explanation ? (
                <div className="card border-ink-700/60 bg-ink-850/50 p-5 text-[12.5px] text-ink-300 leading-relaxed whitespace-pre-wrap">
                  {result.explanation}
                </div>
              ) : null}
            </>
          )}
        </div>
      ) : !submitting ? (
        <EmptyState
          icon={<FlaskConical className="h-5 w-5" aria-hidden />}
          title={t("oddsWorkspace.emptyTitle")}
          description={
            <p>
              {t("oddsWorkspace.emptyDesc")}
            </p>
          }
        />
      ) : null}

      <ValueReportSection report={report} loading={reportLoading} onRefresh={loadReport} />

      <OddsRiskDisclaimer />
    </div>
  );
}

function ValueReportSection({
  report,
  loading,
  onRefresh,
}: {
  report: ValueReportResponse | null;
  loading: boolean;
  onRefresh: () => void;
}) {
  const { t } = useLanguage();
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ChevronRight className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <h2 className="font-heading text-base font-bold text-ink-100">{t("oddsWorkspace.reportTitle")}</h2>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="btn-secondary inline-flex items-center gap-1.5 text-[11px]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden /> {t("oddsWorkspace.refresh")}
        </button>
      </div>
      {loading ? (
        <div className="card border-ink-700/60 bg-ink-850/50 px-4 py-3">
          <LoadingState label={t("oddsWorkspace.loadingReport")} />
        </div>
      ) : report ? (
        <ValueReportPanel markdown={report.report_markdown} disclaimer={report.disclaimer} />
      ) : (
        <div className="card border-ink-700/60 bg-ink-850/50 p-5 text-sm text-ink-400">
          {t("oddsWorkspace.noReport")} {t("oddsWorkspace.noReportHint")}
          <pre className="mt-2 rounded bg-ink-950/70 px-3 py-2 text-[11.5px] font-mono text-ink-200 overflow-x-auto whitespace-pre">
{`python backend/scripts/run_odds_backtest.py \\
  --competition "Premier League" \\
  --season-start "2018-2019" \\
  --season-end "2023-2024" \\
  --model adaptive_ensemble \\
  --odds-provider market_average`}
          </pre>
        </div>
      )}
    </div>
  );
}
