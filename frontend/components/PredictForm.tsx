"use client";

import { useEffect, useMemo, useState } from "react";
import { Loader2, Sparkles, AlertCircle, Calculator } from "lucide-react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { ApiError, predictMatch } from "@/lib/api";
import type {
  Competition,
  FeatureQuality,
  FeatureSummary,
  PredictionResponse,
  ProbabilityAdjustment,
  Team,
} from "@/lib/types";
import { EmptyState } from "@/components/EmptyState";
import { LoadingState } from "@/components/LoadingState";
import { ProbabilityBar } from "@/components/ProbabilityBar";
import { ProbabilityChart } from "@/components/ProbabilityChart";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { ScoreTable } from "@/components/ScoreTable";
import { FeatureSummaryCard } from "@/components/FeatureSummaryCard";
import { FormTrendCard } from "@/components/FormTrendCard";
import { EloDecayCard } from "@/components/EloDecayCard";
import { ProbabilityAdjustmentCard } from "@/components/ProbabilityAdjustmentCard";
import { FeatureQualityCard } from "@/components/FeatureQualityCard";
import { OddsEntryModule } from "@/components/OddsEntryModule";
import { EnrichmentSummaryCard } from "@/components/EnrichmentSummaryCard";
import { BettingMarketsCard } from "@/components/BettingMarketsCard";
import { BookmakerOddsComparisonCard } from "@/components/BookmakerOddsComparisonCard";
import { useLanguage } from "@/lib/i18n";
import { translateName, normalizeToEn } from "@/lib/i18n/names";

interface FormState {
  competition: string;
  home_team: string;
  away_team: string;
  match_date: string;
  max_goals: number;
}

function fmtPct(v: number): string {
  if (!Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

const MODEL_BREAKDOWN_ORDER = [
  "adaptive_ensemble",
  "ensemble",
  "elo",
  "poisson",
  "dixon_coles",
  "feature_adjusted_ensemble",
] as const;

const TONE = {
  low: "bg-rose-500/10 text-rose-400 border border-rose-500/20",
  medium: "bg-amber-500/10 text-amber-400 border border-amber-500/20",
  high: "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20",
} as const;

type Confidence = keyof typeof TONE;

export function PredictForm({
  competitions,
  teamsByCompetition,
}: {
  competitions: Competition[];
  teamsByCompetition: Record<string, Team[]>;
}) {
  const { t, tRaw, locale } = useLanguage();
  const searchParams = useSearchParams();
  const [autoSubmitted, setAutoSubmitted] = useState(false);
  const maxGoalsOptions =
    (tRaw("predictForm.maxGoalsOptions") as Record<string, string> | undefined) ?? {};
  const TONE_LABEL: Record<Confidence, string> = {
    low: t("predictForm.confidenceLow"),
    medium: t("predictForm.confidenceMedium"),
    high: t("predictForm.confidenceHigh"),
  };
  const defaultCompetition = useMemo(() => {
    const hasWorldCup = competitions.some((c) => c.competition === "World Cup");
    return hasWorldCup ? "World Cup" : (competitions[0]?.competition ?? "Premier League");
  }, [competitions]);

  const [form, setForm] = useState<FormState>({
    competition: defaultCompetition,
    home_team: "",
    away_team: "",
    match_date: "",
    max_goals: 6,
  });
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<PredictionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Auto populate and predict when searchParams are present
  useEffect(() => {
    const searchComp = searchParams.get("competition");
    const searchHome = searchParams.get("home_team");
    const searchAway = searchParams.get("away_team");
    const searchDate = searchParams.get("match_date") || "";

    if (searchComp && searchHome && searchAway && !autoSubmitted) {
      setAutoSubmitted(true);
      setForm({
        competition: searchComp,
        home_team: searchHome,
        away_team: searchAway,
        match_date: searchDate,
        max_goals: 6,
      });

      const runAutoPredict = async () => {
        setSubmitting(true);
        setError(null);
        setResult(null);
        try {
          const payload = {
            competition: normalizeToEn(searchComp),
            home_team: normalizeToEn(searchHome).trim(),
            away_team: normalizeToEn(searchAway).trim(),
            match_date: searchDate || undefined,
            max_goals: 6,
          };
          const data = await predictMatch(payload);
          setResult(data);
        } catch (err) {
          const msg =
            err instanceof ApiError
              ? err.message
              : err instanceof Error
                ? err.message
                : t("predictForm.requestFailed");
          setError(msg);
        } finally {
          setSubmitting(false);
        }
      };
      runAutoPredict();
    }
  }, [searchParams, autoSubmitted, t]);

  // Sync form.competition with available competitions.
  useEffect(() => {
    if (competitions.length === 0) return;
    if (!competitions.some((c) => c.competition === form.competition)) {
      setForm((f) => ({ ...f, competition: defaultCompetition }));
    }
  }, [competitions, form.competition, defaultCompetition]);

  const teams = useMemo<Team[]>(
    () => teamsByCompetition[form.competition] ?? [],
    [teamsByCompetition, form.competition],
  );

  const onChange = <K extends keyof FormState>(k: K, v: FormState[K]) => {
    setForm((f) => ({ ...f, [k]: v }));
  };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setResult(null);
    try {
      const payload = {
        competition: normalizeToEn(form.competition),
        home_team: normalizeToEn(form.home_team).trim(),
        away_team: normalizeToEn(form.away_team).trim(),
        match_date: form.match_date || undefined,
        max_goals: form.max_goals,
      };
      const data = await predictMatch(payload);
      setResult(data);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : t("predictForm.requestFailed");
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-5 items-start">
      {/* Form */}
      <form
        onSubmit={onSubmit}
        className="card stadium-glow space-y-5 p-6 lg:col-span-2 border-ink-700/60 bg-ink-850/90 shadow-glass"
        aria-label={t("predictForm.formTitle")}
      >
        <h2 className="font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/40 pb-3">
          {t("predictForm.formTitle")}
        </h2>

        <div>
          <label className="label mb-1.5 block" htmlFor="competition">
            {t("predictForm.competition")}
          </label>
          <select
            id="competition"
            className="input"
            value={form.competition}
            onChange={(e) => onChange("competition", e.target.value)}
            disabled={competitions.length === 0}
          >
            {competitions.length === 0 ? (
              <option>{t("predictForm.noCompetitions")}</option>
            ) : null}
            {competitions.map((c) => (
              <option key={c.competition} value={c.competition} className="bg-ink-900">
                {translateName(c.competition, locale)}
                {c.country && c.country.toLowerCase() !== "international" ? ` (${translateName(c.country, locale)})` : ""}
              </option>
            ))}
          </select>
          {form.competition === "World Cup" && (
            <div className="mt-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs leading-relaxed text-amber-300">
              {t("predictForm.wcLiveWarning")}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label mb-1.5 block" htmlFor="home_team">
              {t("predictForm.homeTeam")}
            </label>
            <input
              id="home_team"
              list="home-team-list"
              className="input"
              value={form.home_team}
              onChange={(e) => onChange("home_team", e.target.value)}
              placeholder={t("predictForm.placeholderHome")}
              required
            />
            <datalist id="home-team-list">
              {teams.map((t) => (
                <option key={t.team} value={translateName(t.team, locale)} />
              ))}
            </datalist>
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="away_team">
              {t("predictForm.awayTeam")}
            </label>
            <input
              id="away_team"
              list="away-team-list"
              className="input"
              value={form.away_team}
              onChange={(e) => onChange("away_team", e.target.value)}
              placeholder={t("predictForm.placeholderAway")}
              required
            />
            <datalist id="away-team-list">
              {teams.map((t) => (
                <option key={t.team} value={translateName(t.team, locale)} />
              ))}
            </datalist>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label mb-1.5 block" htmlFor="match_date">
              {t("predictForm.matchDateOptional")}
            </label>
            <input
              id="match_date"
              type="date"
              className="input"
              value={form.match_date}
              onChange={(e) => onChange("match_date", e.target.value)}
            />
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="max_goals">
              {t("predictForm.maxGoals")}
            </label>
            <select
              id="max_goals"
              className="input"
              value={form.max_goals}
              onChange={(e) => onChange("max_goals", Number(e.target.value))}
            >
              {[4, 5, 6, 7, 8].map((n) => (
                <option key={n} value={n} className="bg-ink-900">
                  {maxGoalsOptions[String(n)] ?? String(n)}
                </option>
              ))}
            </select>
            <p className="mt-1.5 text-[11px] leading-relaxed text-ink-500">
              {t("predictForm.maxGoalsHint")}
            </p>
          </div>
        </div>

        <button
          type="submit"
          className="btn-primary w-full mt-2"
          disabled={submitting || !form.home_team.trim() || !form.away_team.trim()}
        >
          {submitting ? (
            <>
              <Loader2 className="h-4.5 w-4.5 animate-spin" /> {t("predictForm.submitting")}
            </>
          ) : (
            <>
              <Sparkles className="h-4.5 w-4.5" /> {t("predictForm.submit")}
            </>
          )}
        </button>

        <div className="rounded-lg bg-ink-950/40 border border-ink-700/30 p-3 flex gap-2.5 items-start">
          <AlertCircle className="h-4 w-4 text-ink-500 mt-0.5 shrink-0" />
          <p className="text-[11px] leading-relaxed text-ink-400">
            {t("predictForm.inputHint")}
          </p>
        </div>
      </form>

      {/* Result */}
      <div className="space-y-6 lg:col-span-3">
        {error ? (
          <div className="card border-rose-500/30 bg-rose-500/5 p-5 text-sm text-rose-400 flex flex-col gap-1.5 animate-fade-in-up">
            <p className="font-heading font-bold uppercase tracking-wider text-rose-300">
              {t("predictForm.failedTitle")}
            </p>
            <p className="text-rose-400/90 leading-relaxed font-medium">{error}</p>
          </div>
        ) : null}

        {!result && !error && !submitting ? (
          <EmptyState
            title={t("predictForm.emptyTitle")}
            description={t("predictForm.emptyDesc")}
          />
        ) : null}

        {submitting ? (
          <div className="card p-8 bg-ink-850/80 border-ink-700/60 shadow-glass">
            <LoadingState label={t("predictForm.loadingHint")} />
          </div>
        ) : null}

        {result ? <PredictResult data={result} toneLabel={TONE_LABEL} /> : null}
        {result ? <BookmakerOddsComparisonCard prediction={result} /> : null}
        {result ? <BettingMarketsCard prediction={result} /> : null}
        {result ? <EnrichmentSummaryCard prediction={result} /> : null}
        {result ? <OddsEntryModule prediction={result} /> : null}
      </div>
    </div>
  );
}

function PredictResult({ data, toneLabel }: { data: PredictionResponse; toneLabel: Record<Confidence, string> }) {
  const { t, locale } = useLanguage();
  const bgIllustration = data.competition.toLowerCase().includes("world cup")
    ? "/images/mexico_cultural_soccer.png"
    : "/images/la_sunset_stadium.png";

  const modelLabels: Record<string, string> = {
    elo: t("predictForm.modelElo"),
    poisson: t("predictForm.modelPoisson"),
    dixon_coles: t("predictForm.modelDixonColes"),
    ensemble: t("predictForm.modelFixedEnsemble"),
    adaptive_ensemble: t("predictForm.modelAdaptiveEnsemble"),
    feature_adjusted_ensemble: t("predictForm.modelLegacyFAE"),
  };
  const modelEntries = Object.entries(data.model_breakdown ?? {})
    .filter((entry): entry is [string, NonNullable<typeof entry[1]>] => entry[1] != null)
    .sort(([a], [b]) => {
      const ai = MODEL_BREAKDOWN_ORDER.indexOf(a as (typeof MODEL_BREAKDOWN_ORDER)[number]);
      const bi = MODEL_BREAKDOWN_ORDER.indexOf(b as (typeof MODEL_BREAKDOWN_ORDER)[number]);
      if (ai === -1 && bi === -1) return a.localeCompare(b);
      if (ai === -1) return 1;
      if (bi === -1) return -1;
      return ai - bi;
    });

  return (
    <div className="space-y-6 animate-fade-in-up">
      <RiskDisclaimer />

      {/* VS Match Card */}
      <div className="card relative overflow-hidden bg-gradient-to-br from-ink-850 via-ink-900 to-ink-950 border-ink-700/60 shadow-glass">
        {/* Saturated host-city background illustration overlay */}
        <div 
          className="absolute inset-0 bg-cover bg-center opacity-[0.08] mix-blend-screen pointer-events-none"
          style={{ backgroundImage: `url('${bgIllustration}')` }}
        />
        {/* Banner header */}
        <div className="relative z-10 border-b border-ink-700/40 bg-ink-950/40 px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5">
            <span className="text-xs font-bold tracking-wider uppercase text-accent-homeGlow">
              {translateName(data.competition, locale)}
            </span>
            {data.match_date ? (
              <p className="text-[10px] text-ink-500 font-mono tracking-wider">{data.match_date}</p>
            ) : null}
          </div>
          <span
            className={`badge ${TONE[data.confidence]}`}
            aria-label={t("predictForm.ariaConfidence", { label: toneLabel[data.confidence] })}
          >
            {toneLabel[data.confidence]}
          </span>
        </div>

        {/* Stadium VS Panel */}
        <div className="relative z-10 p-6 md:p-8 flex flex-col items-center justify-center border-b border-ink-700/30">
          <div className="w-full flex items-center justify-between max-w-lg gap-4">
            <div className="flex-1 text-center space-y-1">
              <span className="inline-block px-2 py-0.5 rounded text-[10px] uppercase font-bold tracking-wider bg-accent-home/10 text-accent-homeGlow mb-1">
                {t("predictForm.homeLabel")}
              </span>
              <p className="font-heading text-lg md:text-2xl font-extrabold text-ink-100 tracking-wide break-words">
                {translateName(data.home_team, locale)}
              </p>
            </div>

            <div className="flex flex-col items-center justify-center px-4 shrink-0">
              <div className="relative flex items-center justify-center h-12 w-12 rounded-full border border-ink-700 bg-ink-950 shadow-inner">
                <span className="font-heading text-xs font-extrabold text-ink-400 tracking-wider">
                  {locale === "zh" ? "对阵" : "VS"}
                </span>
                <div className="absolute -inset-0.5 rounded-full border border-indigo-500/10 animate-ping opacity-30" />
              </div>
            </div>

            <div className="flex-1 text-center space-y-1">
              <span className="inline-block px-2 py-0.5 rounded text-[10px] uppercase font-bold tracking-wider bg-accent-away/10 text-accent-awayGlow mb-1">
                {t("predictForm.awayLabel")}
              </span>
              <p className="font-heading text-lg md:text-2xl font-extrabold text-ink-100 tracking-wide break-words">
                {translateName(data.away_team, locale)}
              </p>
            </div>
          </div>
        </div>

        {/* Narrative Explanation */}
        <div className="relative z-10 p-5 bg-ink-900/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1">
            <p className="label text-ink-400">{t("predictForm.llmTitle")}</p>
            <p className="text-sm leading-relaxed text-ink-300 font-medium">
              {data.explanation}
            </p>
          </div>
          <div className="shrink-0 flex items-center">
            <Link
              href={`/odds?competition=${encodeURIComponent(data.competition)}&home_team=${encodeURIComponent(data.home_team)}&away_team=${encodeURIComponent(data.away_team)}${data.match_date ? `&match_date=${encodeURIComponent(data.match_date)}` : ""}`}
              className="btn-primary py-2 px-4 text-xs inline-flex items-center gap-1.5 shadow-glow-home hover:scale-[1.02] transition-all duration-200"
            >
              <Calculator className="h-3.5 w-3.5" />
              前往赔率价值分析 (Kelly/EV)
            </Link>
          </div>
        </div>
      </div>

      {/* Probabilities Row */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="card p-5 border-ink-700/50 shadow-md">
          <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
            {t("predictForm.winProbTitle")}
          </h3>
          <ProbabilityBar
            items={[
              { label: t("predictForm.homeWinLabel", { name: data.home_team }), value: data.home_win_probability, color: "home", side: "home" },
              { label: t("predictForm.draw") + " (DRAW)", value: data.draw_probability, color: "draw", side: "home" },
              { label: t("predictForm.awayWinLabel", { name: data.away_team }), value: data.away_win_probability, color: "away", side: "away" },
            ]}
          />
        </div>

        <div className="card p-5 border-ink-700/50 shadow-md flex flex-col">
          <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
            {t("predictForm.probChartTitle")}
          </h3>
          <div className="flex-1 flex items-center justify-center min-h-[200px]">
            <ProbabilityChart
              homeWin={data.home_win_probability}
              draw={data.draw_probability}
              awayWin={data.away_win_probability}
            />
          </div>
        </div>
      </div>

      {/* xG + Elo Grid */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <KpiBox label={t("predictForm.homeXG")} value={data.expected_goals_home.toFixed(2)} accent="home" />
        <KpiBox label={t("predictForm.awayXG")} value={data.expected_goals_away.toFixed(2)} accent="away" />
        <KpiBox
          label={t("predictForm.homeElo")}
          value={data.home_elo != null ? data.home_elo.toFixed(0) : "—"}
        />
        <KpiBox
          label={t("predictForm.awayElo")}
          value={data.away_elo != null ? data.away_elo.toFixed(0) : "—"}
        />
      </div>

      {/* 第四阶段：特征工程卡片 */}
      <Phase4Cards data={data} />

      {/* Top Score Matrix */}
      <div className="card p-5 border-ink-700/50 shadow-md">
        <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
          {t("predictForm.topScoresTitle")}
        </h3>
        <ScoreTable scores={data.top_scores} topN={5} />
      </div>

      {/* Model Breakdown cards */}
      {modelEntries.length > 0 ? (
        <div className="card p-5 border-ink-700/50 shadow-md">
          <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
            {t("predictForm.modelBreakdownTitle")}
          </h3>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {modelEntries.map(([k, m]) => (
              <div key={k} className="rounded-xl border border-ink-700/50 bg-ink-950/20 p-4 transition-all duration-200 hover:border-indigo-500/25">
                <p className="label mb-3 text-ink-400 border-b border-ink-700/30 pb-1.5">
                  {modelLabels[k] ?? k.replace(/_/g, " ")}
                </p>
                <ul className="space-y-2 text-xs">
                  <li className="flex justify-between items-center">
                    <span className="text-ink-400">{t("predictForm.homeWin")}</span>
                    <span className="stat-num font-bold text-accent-homeGlow">
                      {fmtPct(m.home_win)}
                    </span>
                  </li>
                  <li className="flex justify-between items-center">
                    <span className="text-ink-400">{t("predictForm.draw")}</span>
                    <span className="stat-num font-bold text-accent-drawGlow">
                      {fmtPct(m.draw)}
                    </span>
                  </li>
                  <li className="flex justify-between items-center">
                    <span className="text-ink-400">{t("predictForm.awayWin")}</span>
                    <span className="stat-num font-bold text-accent-awayGlow">
                      {fmtPct(m.away_win)}
                    </span>
                  </li>
                </ul>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {/* Data quality card */}
      {data.data_quality_note ? (
        <div className="rounded-xl border border-ink-700/40 bg-ink-800/20 p-4 text-xs text-ink-400 flex flex-col gap-1.5">
          <p className="label text-ink-400">{t("predictForm.dataQualityTitle")}</p>
          <p className="leading-relaxed font-medium">{data.data_quality_note}</p>
        </div>
      ) : null}
    </div>
  );
}

function KpiBox({
  label,
  value,
  accent = "default",
}: {
  label: string;
  value: string;
  accent?: "default" | "home" | "away";
}) {
  const borderClass = {
    default: "border-ink-700/60 hover:border-white/20 bg-ink-800/30",
    home: "border-accent-home/40 bg-accent-home/5 hover:border-accent-home hover:shadow-glow-home hover:scale-[1.02]",
    away: "border-accent-away/40 bg-accent-away/5 hover:border-accent-away hover:shadow-glow-away hover:scale-[1.02]",
  };
  
  const textClass = {
    default: "text-ink-200",
    home: "text-accent-homeGlow [text-shadow:0_0_12px_rgba(61,107,255,0.2)]",
    away: "text-accent-awayGlow [text-shadow:0_0_12px_rgba(255,31,77,0.2)]",
  };

  return (
    <div className={`rounded-xl border p-4 transition-all duration-300 ${borderClass[accent]}`}>
      <p className="label text-ink-400">{label}</p>
      <p className={`mt-2 font-heading text-2xl font-black stat-num ${textClass[accent]}`}>
        {value}
      </p>
    </div>
  );
}

/**
 * 第四阶段：特征工程相关卡片。
 * 所有字段向后兼容（API 可能不返回这些字段）。
 */
function Phase4Cards({ data }: { data: PredictionResponse }) {
  const summary: FeatureSummary | null | undefined = data.feature_summary ?? null;
  const quality: FeatureQuality | null | undefined = data.feature_quality ?? null;
  const adj: ProbabilityAdjustment | null | undefined =
    data.probability_adjustment ?? null;

  // 提取 form 序列（兼容后端可能放在 feature_payload 里）
  const payload = (data.feature_payload ?? {}) as Record<string, unknown>;
  const homeForm = ((payload.home_team_features as Record<string, unknown> | undefined)?.form ?? {}) as Record<string, unknown>;
  const awayForm = ((payload.away_team_features as Record<string, unknown> | undefined)?.form ?? {}) as Record<string, unknown>;

  const hasAny =
    Boolean(summary) ||
    Boolean(quality) ||
    Boolean(adj) ||
    Boolean(data.feature_explanation);
  if (!hasAny) return null;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <FeatureSummaryCard
          summary={summary}
          homeTeam={data.home_team}
          awayTeam={data.away_team}
        />
        <FormTrendCard
          summary={summary}
          homeTeam={data.home_team}
          awayTeam={data.away_team}
          homeFormLong={(homeForm.last_10_form as string) ?? null}
          awayFormLong={(awayForm.last_10_form as string) ?? null}
          homeHomeForm={(homeForm.home_last_5_form as string) ?? null}
          awayAwayForm={(awayForm.away_last_5_form as string) ?? null}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <EloDecayCard
          summary={summary}
          homeTeam={data.home_team}
          awayTeam={data.away_team}
        />
        <ProbabilityAdjustmentCard
          adj={adj}
          homeTeam={data.home_team}
          awayTeam={data.away_team}
        />
      </div>

      <FeatureQualityCard quality={quality} />

      {data.feature_explanation ? (
        <div className="card p-5 border-ink-700/50 shadow-md">
          <h3 className="mb-3 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
            特征中文解读
          </h3>
          <p className="text-sm leading-relaxed text-ink-300 font-medium">
            {data.feature_explanation}
          </p>
        </div>
      ) : null}
    </div>
  );
}
