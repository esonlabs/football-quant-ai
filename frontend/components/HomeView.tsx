"use client";

/**
 * HomeView
 *
 * FIFA WC26-inspired home page:
 *  - Big bold display "26" lockup as a metaphor for "two halves: research + application"
 *  - Host-city color blocks (mex / mia / lax / dal / sea) for theme selection
 *  - Marquee announcement strip below navbar
 *  - Stadium-glow hero card
 */

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Calculator,
  Database,
  FlaskConical,
  Globe2,
  LineChart,
  ShieldCheck,
  TrendingUp,
  Trophy,
  Wallet,
} from "lucide-react";
import { CoveragePanel } from "@/components/CoveragePanel";
import { EmptyState } from "@/components/EmptyState";
import { LoadingState } from "@/components/LoadingState";
import { StatCard } from "@/components/StatCard";
import { AffiliateList } from "@/components/seo/AffiliateCard";
import { DisplayNumber, Marquee, SectionTitle } from "@/components/Display";
import type { AffiliateItem } from "@/lib/seo/affiliates";
import { useLanguage } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";

export interface HomeViewProps {
  healthOk: boolean | null;
  healthDegraded: boolean;
  healthErrorMessage?: string;
  competitionsCount: number | null;
  totalMatches: number | null;
  leagueItems: Array<{ slug: string; name: string; match_count: number; goal_count: number }>;
  worldcupItems: Array<{
    year: number;
    match_count: number;
    champion?: string | null;
    has_results: boolean;
  }>;
  affiliates: AffiliateItem[];
}

const MARQUEE_ITEMS_EN = [
  "Football Quant AI · 2026 WC predictive models live",
  "Elo · Poisson · Dixon-Coles · 200+ leagues",
  "Free probability & EV calculators",
  "Research-grade backtests, transparent math",
  "Educational use only · 18+",
];
const MARQUEE_ITEMS_ZH = [
  "Football Quant AI · 2026 世界杯量化模型上线",
  "Elo · Poisson · Dixon-Coles · 覆盖 200+ 联赛",
  "免费概率与价值计算器",
  "可验证的回测 · 透明的数学",
  "仅供学术研究使用 · 18+",
];

const CITY_TILES = [
  { code: "mex", name: "MEX" },
  { code: "mia", name: "MIA" },
  { code: "lax", name: "LAX" },
  { code: "dal", name: "DAL" },
  { code: "sea", name: "SEA" },
  { code: "tor", name: "TOR" },
];

export function HomeView(props: HomeViewProps) {
  const { t, tRaw, locale, dict } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  const marqueeItems = (tRaw("homeView.marquee") as string[]) ?? [];
  const cityNames = (tRaw("homeView.cityNames") as Record<string, string>) ?? {};

  const TOOL_LINKS = [
    { href: "/tools/implied-probability",       label: t("home.toolsImplied"), icon: Calculator },
    { href: "/tools/ev-calculator",            label: t("home.toolsEV"),      icon: TrendingUp },
    { href: "/tools/kelly-calculator",         label: t("home.toolsKelly"),   icon: Wallet },
    { href: "/tools/poisson-score-calculator", label: t("home.toolsPoisson"), icon: FlaskConical },
    { href: "/tools/elo-explainer",            label: t("home.toolsElo"),     icon: LineChart },
    { href: "/tools/football-glossary",        label: t("home.toolsGlossary"),icon: BookOpen },
  ];

  const FAQ = dict.home.faq;

  return (
    <div className="space-y-12 animate-fade-in-up">
      {/* ====== Marquee Announcement Strip ====== */}
      <Marquee items={marqueeItems} />

      {/* ====== Hero: WC26-style stacked display lockup ====== */}
      <section className="relative overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-ink-925 via-ink-900 to-ink-950 shadow-card-strong">
        {/* Diagonal stripe overlay */}
        <div className="pointer-events-none absolute inset-0 bg-diag-stripes opacity-40" />
        {/* Top accent line */}
        <div className="absolute top-0 left-[10%] right-[10%] h-px bg-gradient-to-r from-transparent via-brand/70 to-transparent" />
        {/* Stadium radial light wash */}
        <div className="pointer-events-none absolute inset-0 bg-stadium-radial" />
        {/* Background Image: Los Angeles Sunset Stadium Illustration */}
        <div 
          className="absolute inset-y-0 right-0 w-full md:w-[60%] lg:w-[50%] bg-cover bg-no-repeat bg-center opacity-30 mix-blend-screen pointer-events-none"
          style={{ 
            backgroundImage: "url('/images/la_sunset_stadium.png')",
            maskImage: "linear-gradient(to right, transparent, black 35%)",
            WebkitMaskImage: "linear-gradient(to right, transparent, black 35%)"
          }}
        />

        <div className="relative grid grid-cols-1 md:grid-cols-12 gap-8 p-6 sm:p-10 lg:p-14">
          <div className="md:col-span-7 lg:col-span-8 space-y-6 sm:space-y-7">
            <span className="badge-glow">
              <ShieldCheck className="h-3.5 w-3.5" /> {t("homeView.badge")}
            </span>

            {/* WC26-inspired lockup: two stacked display lines.
                line 1 in solid brand-gold, line 2 in white for contrast.
                BOTH lines use display-2xl on mobile and scale up smoothly. */}
            <div className="space-y-1 sm:space-y-2 pt-1">
              <DisplayNumber
                text="FOOTBALL"
                subtitle="RESEARCH · 研究"
                variant="brand"
                textClassName="text-[3.25rem] sm:text-7xl lg:text-[7.5rem]"
              />
              <DisplayNumber
                text="QUANT AI"
                subtitle="APPLICATION · 应用"
                variant="ghost"
                textClassName="text-[3.25rem] sm:text-7xl lg:text-[7.5rem]"
              />
            </div>

            <p className={["pt-2 text-sm sm:text-base font-bold tracking-[0.32em] uppercase text-brand", fontClass].join(" ")}>
              {t("home.tagline")}
            </p>
            <p className={["text-sm sm:text-base leading-relaxed text-ink-300 max-w-2xl", fontClass].join(" ")}>
              {t("home.description")}
            </p>

            <div className="pt-2 flex flex-wrap gap-3">
              <Link href="/predict" className="btn-primary">
                <LineChart className="h-4 w-4" /> {t("home.ctaPredictor")}
              </Link>
              <Link href="/free-football-prediction-tool" className="btn-ghost">
                <Calculator className="h-4 w-4" /> {t("home.ctaDemo")}
              </Link>
              <Link href="/tools" className="btn-outline-brand">
                <Calculator className="h-4 w-4" /> {t("home.ctaAllTools")}
              </Link>
            </div>
          </div>

          {/* Right: stadium info card */}
          <div className="md:col-span-5 lg:col-span-4 hidden md:flex flex-col gap-3 p-5 rounded-xl border border-white/10 bg-ink-950/70 backdrop-blur min-w-[260px] shadow-inner self-start">
            <p className={["label border-b border-white/8 pb-2 mb-1", fontClass].join(" ")}>
              {t("home.siteFeatures")}
            </p>
            <div className="flex items-center justify-between text-xs">
              <span className="text-ink-400">{t("home.models")}</span>
              <span className="font-mono text-ink-100">Elo · Poisson · DC</span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-ink-400">{t("home.backtestFeature")}</span>
              <span className="font-mono text-good">✓ {t("dataStatus.connected")}</span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-ink-400">{t("home.dataSource")}</span>
              <span className="font-mono text-ink-100">openfootball + FD</span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-ink-400">{t("home.freeTools")}</span>
              <span className="font-mono text-brand">7</span>
            </div>
          </div>
        </div>

        {/* Host-city color strip pinned to the BOTTOM of the hero
            so it never overlaps with the headline. */}
        <div className="relative border-t border-white/8 bg-ink-950/40">
          <div className="grid grid-cols-3 sm:grid-cols-6">
            {CITY_TILES.slice(0, 6).map((c, i) => (
              <div
                key={c.code}
                className={`relative h-2 bg-c26-${c.code} ${i > 0 ? "border-l border-white/10" : ""}`}
                aria-hidden
              />
            ))}
          </div>
        </div>
      </section>

      {/* ====== Backend status banner ====== */}
      {props.healthErrorMessage ? (
        <div className="card border-rose-500/30 bg-rose-500/5 p-6 animate-pulse-subtle">
          <EmptyState
            title={t("home.backendOffline")}
            description={
              <div className="space-y-3 text-left">
                <p className="text-rose-400 text-sm">
                  {t("home.backendOfflineHint")}
                </p>
                <pre className="rounded-lg bg-ink-950/90 border border-white/8 p-4 text-[12px] font-mono leading-relaxed text-rose-300">
                  <code>{`cd football-quant-ai/backend\npython -m venv .venv\n.venv\\Scripts\\activate\npip install -r requirements.txt\nuvicorn main:app --reload`}</code>
                </pre>
                <p className="text-xs text-ink-400">
                  Default URL <code className="text-ink-200">http://127.0.0.1:8000</code>.
                  Override via <code>NEXT_PUBLIC_API_BASE_URL</code>.
                </p>
              </div>
            }
          />
        </div>
      ) : props.healthDegraded ? (
        <div className="card border-amber-500/30 bg-amber-500/5 p-6">
          <EmptyState
            title={t("home.backendDbNotReady")}
            description={
              <div className="space-y-2 text-left text-sm text-amber-300">
                <p>{t("home.backendDbNotReadyHint")}</p>
                <pre className="rounded bg-ink-950/80 p-3 text-xs font-mono text-ink-300 border border-white/8">
                  <code>python backend/scripts/run_all_pipeline.py</code>
                </pre>
              </div>
            }
          />
        </div>
      ) : null}

      {/* ====== Stat cards ====== */}
      <section>
        <SectionTitle
          eyebrow={t("homeView.sectionStatusEyebrow")}
          title={t("homeView.sectionStatusTitle")}
          description={t("homeView.sectionStatusDesc")}
          className="mb-4"
        />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            title={t("home.systemStatus")}
            value={props.healthOk ? t("dataStatus.connected") : t("dataStatus.offline")}
            hint="FastAPI + SQLite"
            icon={<Database className="h-4 w-4" />}
            accent={props.healthOk ? "good" : "warn"}
          />
          <StatCard
            title={t("home.competitions")}
            value={
              props.competitionsCount == null ? (
                <LoadingState label={t("common.loading")} />
              ) : (
                props.competitionsCount
              )
            }
            hint={t("home.worldCupPlusTop5")}
            icon={<BarChart3 className="h-4 w-4" />}
            accent="home"
          />
          <StatCard
            title={t("home.matches")}
            value={
              props.totalMatches == null ? (
                <LoadingState label={t("common.loading")} />
              ) : (
                props.totalMatches.toLocaleString()
              )
            }
            hint={t("home.indexedInSqlite")}
            icon={<TrendingUp className="h-4 w-4" />}
            accent="draw"
          />
          <StatCard
            title={t("home.models")}
            value="Elo · Poisson · DC"
            hint={t("home.weightedEnsemble")}
            icon={<LineChart className="h-4 w-4" />}
            accent="away"
          />
        </div>
      </section>

      {/* ====== Host-city color tiles — quick-jump to leagues ====== */}
      <section>
        <SectionTitle
          eyebrow={t("homeView.sectionCitiesEyebrow")}
          title={t("homeView.sectionCitiesTitle")}
          description={t("homeView.sectionCitiesDesc")}
          className="mb-4"
        />
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
          {CITY_TILES.map((c) => {
            const cityName = cityNames[c.code] ?? c.code;
            const hoverStyleMap: Record<string, string> = {
              mex: "hover:border-c26-mex hover:shadow-glow-mex",
              mia: "hover:border-c26-mia hover:shadow-glow-mia",
              lax: "hover:border-c26-lax hover:shadow-glow-lax",
              dal: "hover:border-c26-dal hover:shadow-glow-dal",
              sea: "hover:border-c26-sea hover:shadow-glow-sea",
              tor: "hover:border-c26-tor hover:shadow-glow-tor",
            };
            return (
              <Link
                key={c.code}
                href="/leagues"
                className={`group relative h-20 sm:h-24 rounded-lg overflow-hidden border border-white/10 transition-all duration-300 hover:-translate-y-0.5 ${hoverStyleMap[c.code] ?? ""}`}
              >
                <div className={`absolute inset-0 bg-c26-${c.code} opacity-90`} />
                <div className={`absolute inset-0 bg-gradient-to-br from-transparent to-ink-950/70`} />
                <div className="relative h-full flex flex-col items-start justify-end p-2 z-10">
                  <span className="font-heading font-black text-ink-950 text-lg sm:text-xl leading-none">
                    {c.name}
                  </span>
                  <span className="text-[10px] font-semibold tracking-wider text-ink-50/90 uppercase">
                    {cityName}
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* ====== SEO Entry Cards ====== */}
      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Link
          href="/world-cup"
          className="card group relative overflow-hidden p-5 hover:border-c26-mex/60 hover:shadow-glow-mex"
        >
          <div 
            className="absolute inset-0 bg-cover bg-center opacity-10 group-hover:opacity-20 transition-opacity duration-300 pointer-events-none"
            style={{ backgroundImage: "url('/images/mexico_cultural_soccer.png')" }}
          />
          <div className="relative z-10 flex items-center justify-between">
            <Trophy className="h-5 w-5 text-c26-mex" />
            <span className="chip">WC</span>
          </div>
          <h2 className={["relative z-10 mt-3 text-sm font-bold text-ink-50", fontClass].join(" ")}>
            {t("home.seoWorldCup")}
          </h2>
          <p className={["relative z-10 mt-1 text-xs text-ink-400", fontClass].join(" ")}>
            {t("home.seoWorldCupDesc")}
          </p>
        </Link>
        <Link
          href="/leagues"
          className="card group relative overflow-hidden p-5 hover:border-c26-mia/60 hover:shadow-glow-mia"
        >
          <div 
            className="absolute inset-0 bg-cover bg-center opacity-10 group-hover:opacity-20 transition-opacity duration-300 pointer-events-none"
            style={{ backgroundImage: "url('/images/miami_ocean_pitch.png')" }}
          />
          <div className="relative z-10 flex items-center justify-between">
            <Globe2 className="h-5 w-5 text-c26-mia" />
            <span className="chip">200+</span>
          </div>
          <h2 className={["relative z-10 mt-3 text-sm font-bold text-ink-50", fontClass].join(" ")}>
            {t("home.seoLeagues")}
          </h2>
          <p className={["relative z-10 mt-1 text-xs text-ink-400", fontClass].join(" ")}>
            {t("home.seoLeaguesDesc")}
          </p>
        </Link>
        <Link
          href="/free-football-prediction-tool"
          className="card group relative overflow-hidden p-5 hover:border-brand/60 hover:shadow-glow-lax"
        >
          <div 
            className="absolute inset-0 bg-cover bg-center opacity-10 group-hover:opacity-20 transition-opacity duration-300 pointer-events-none"
            style={{ backgroundImage: "url('/images/la_sunset_stadium.png')" }}
          />
          <div className="relative z-10 flex items-center justify-between">
            <Calculator className="h-5 w-5 text-brand" />
            <span className="chip">FREE</span>
          </div>
          <h2 className={["relative z-10 mt-3 text-sm font-bold text-ink-50", fontClass].join(" ")}>
            {t("home.seoDemo")}
          </h2>
          <p className={["relative z-10 mt-1 text-xs text-ink-400", fontClass].join(" ")}>
            {t("home.seoDemoDesc")}
          </p>
        </Link>
      </section>

      {/* ====== Free tools grid ====== */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <SectionTitle
            eyebrow="FREE TOOLS"
            title={t("home.freeCalculators")}
          />
          <Link href="/tools" className="text-xs text-brand hover:text-c26-lax font-bold">
            {t("common.viewAll")} <ArrowRight className="inline h-3 w-3" />
          </Link>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {TOOL_LINKS.map((tt) => {
            const Icon = tt.icon;
            return (
              <Link
                key={tt.href}
                href={tt.href}
                className="card p-3 text-xs text-ink-200 hover:border-brand hover:shadow-glow-lax"
              >
                <Icon className="h-4 w-4 text-brand" />
                <div className="mt-1.5 font-semibold">{tt.label}</div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* ====== Featured leagues ====== */}
      {props.leagueItems.length > 0 ? (
        <section>
          <div className="mb-3 flex items-center justify-between">
            <SectionTitle
              eyebrow="LEAGUES"
              title={t("home.featuredLeagues")}
            />
            <Link href="/leagues" className="text-xs text-brand hover:text-c26-lax font-bold">
              {t("common.viewAll")} <ArrowRight className="inline h-3 w-3" />
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5">
            {props.leagueItems.map((l) => (
              <Link
                key={l.slug}
                href={`/leagues/${l.slug}`}
                className="card p-3 text-xs text-ink-200 hover:border-accent-home hover:shadow-glow-home"
              >
                <div className="font-bold">{translateName(l.name, locale)}</div>
                <div className="text-[10px] text-ink-400">
                  {l.match_count} {t("home.matchesUnit")} · {l.goal_count} {t("home.goalsUnit")}
                </div>
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {/* ====== World Cup editions ====== */}
      {props.worldcupItems.length > 0 ? (
        <section>
          <div className="mb-3 flex items-center justify-between">
            <SectionTitle
              eyebrow="WORLD CUP"
              title={t("home.worldCupEditions")}
            />
            <Link href="/world-cup" className="text-xs text-brand hover:text-c26-lax font-bold">
              {t("home.allEditions")} <ArrowRight className="inline h-3 w-3" />
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-6">
            {props.worldcupItems.map((w) => (
              <Link
                key={w.year}
                href={`/world-cup/${w.year}`}
                className="card p-3 text-xs text-ink-200 hover:border-c26-mex hover:shadow-glow-mex"
              >
                <div className="font-heading font-extrabold text-2xl text-shine">
                  {w.year}
                </div>
                <div className="text-[10px] text-ink-400">
                  {w.match_count} {t("home.matchesUnit")}
                </div>
                {w.champion ? (
                  <div className="text-[10px] text-brand font-bold">
                    {t("home.champion")}: {translateName(w.champion, locale)}
                  </div>
                ) : null}
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {/* ====== Guides + Glossary ====== */}
      <section className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <Link href="/guides" className="card p-5 hover:border-c26-sea hover:shadow-glow-sea">
          <BookOpen className="h-5 w-5 text-c26-sea" />
          <h3 className={["mt-2 text-sm font-bold text-ink-50", fontClass].join(" ")}>
            {t("home.guidesTitle")}
          </h3>
          <p className={["text-xs text-ink-400", fontClass].join(" ")}>
            {t("home.guidesDesc")}
          </p>
        </Link>
        <Link href="/tools/football-glossary" className="card p-5 hover:border-c26-dal hover:shadow-glow-dal">
          <BookOpen className="h-5 w-5 text-c26-dal" />
          <h3 className={["mt-2 text-sm font-bold text-ink-50", fontClass].join(" ")}>
            {t("home.glossaryTitle")}
          </h3>
          <p className={["text-xs text-ink-400", fontClass].join(" ")}>
            {t("home.glossaryDesc")}
          </p>
        </Link>
      </section>

      {/* ====== Affiliates ====== */}
      <AffiliateList items={props.affiliates} />

      {/* ====== FAQ ====== */}
      <section className="rounded-xl border border-white/10 bg-ink-900/70 p-5">
        <h2 className={["mb-3 text-sm font-bold uppercase tracking-[0.18em] text-ink-300", fontClass].join(" ")}>
          {t("home.faqTitle")}
        </h2>
        <div className="space-y-3">
          {FAQ.map((it, idx) => (
            <details
              key={idx}
              className="rounded-md border border-white/8 bg-ink-850 p-3 hover:border-brand/40"
            >
              <summary className={["cursor-pointer text-sm font-semibold text-ink-100", fontClass].join(" ")}>
                {it.q}
              </summary>
              <p className={["mt-2 text-sm leading-relaxed text-ink-300", fontClass].join(" ")}>
                {it.a}
              </p>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}
