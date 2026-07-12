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
import { JsonLd } from "@/components/seo/JsonLd";
import { webSiteLd, organizationLd, breadcrumbLd, datasetLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import {
  ApiError,
  getCompetitions,
  getCoverage,
  getHealth,
  getSeoLeagues,
  getSeoWorldcup,
} from "@/lib/api";
import { HomeView } from "@/components/HomeView";
import { getAffiliates } from "@/lib/seo/affiliates";
import { en } from "@/lib/i18n/en";
import { zh } from "@/lib/i18n/zh";
import { cookies } from "next/headers";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

function getLocaleFromCookies(): Locale {
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh" || v === "en") return v;
  } catch {
    // ignore
  }
  return "en";
}

export const metadata = buildSeoMetadata({
  title: "Football Quant AI | Football Probability Analysis and Match Data Tools",
  description:
    "Football Quant AI provides football probability analysis, historical match data, model backtesting and free calculators for football data research and education.",
  path: "/",
  keywords: [
    "football probability analysis",
    "football match data",
    "model backtesting",
    "free probability calculators",
    "xG research",
  ],
});

export default async function HomePage() {
  const [health, competitions, coverage, leagues, worldcup] =
    await Promise.allSettled([
      getHealth(),
      getCompetitions(),
      getCoverage(),
      getSeoLeagues(),
      getSeoWorldcup(),
    ]);

  const healthOk =
    health.status === "fulfilled" ? health.value.database_connected : null;
  const healthDegraded =
    health.status === "fulfilled" && !health.value.database_connected;
  const healthErr = health.status === "rejected" ? health.reason : null;
  const healthErrorMessage = healthErr instanceof ApiError ? healthErr.message : undefined;

  const totalMatches =
    competitions.status === "fulfilled"
      ? competitions.value.reduce(
          (acc, c) => acc + (c.match_count || 0),
          0,
        )
      : null;

  const competitionsCount =
    competitions.status === "fulfilled" ? competitions.value.length : null;

  const leagueItems =
    leagues.status === "fulfilled" ? leagues.value.items.slice(0, 5) : [];
  const worldcupItems =
    worldcup.status === "fulfilled"
      ? worldcup.value.items.filter((w: { has_results: boolean }) => w.has_results).slice(0, 6)
      : [];

  const affiliates = getAffiliates();

  // Render structured data using locale-aware copy (server-side).
  const locale = getLocaleFromCookies();
  const dict = locale === "zh" ? zh : en;
  const faq = dict.home.faq.map((it) => ({ question: it.q, answer: it.a }));
  void coverage; // Reserved for future per-locale SEO content.

  return (
    <>
      <JsonLd
        data={[
          webSiteLd({ searchPath: "/teams" }),
          organizationLd(),
          breadcrumbLd([{ name: dict.nav.home, url: "/" }]),
          datasetLd({
            name: "Football Quant AI open dataset",
            description: dict.home.description,
            path: "/coverage",
          }),
          softwareApplicationLd({
            name: "Football Quant AI",
            description: dict.home.description,
            path: "/",
          }),
          faqLd(faq),
        ]}
      />
      <HomeView
        healthOk={healthOk}
        healthDegraded={healthDegraded}
        healthErrorMessage={healthErrorMessage}
        competitionsCount={competitionsCount}
        totalMatches={totalMatches}
        leagueItems={leagueItems}
        worldcupItems={worldcupItems}
        affiliates={affiliates}
      />
    </>
  );
}
