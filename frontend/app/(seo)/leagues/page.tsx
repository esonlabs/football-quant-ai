import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { LeagueStatsCard } from "@/components/seo/LeagueStatsCard";
import { InternalLinkGrid } from "@/components/seo/InternalLinkGrid";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd } from "@/lib/seo/jsonld";
import { LEAGUE_SLUGS } from "@/lib/seo/sitemap";
import { getSeoLeagues } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { DICTS } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

function detectLocale(): Locale {
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh" || v === "en") return v;
  } catch {
    // ignore
  }
  return "en";
}

export const metadata = buildSeoMetadata({
  title: "Top European Football Leagues Match Data and Statistics",
  description:
    "Match data, team counts, goal totals and 1X2 distributions for the top European football leagues. Free probability tools and team-level pages for football data research.",
  path: "/leagues",
  keywords: [
    "Premier League data",
    "La Liga data",
    "Serie A data",
    "Bundesliga data",
    "Ligue 1 data",
  ],
});

export default async function LeaguesIndex() {
  const leagues = await getSeoLeagues().catch(() => null);
  const items = leagues?.items || [];
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: locale === "zh" ? "联赛" : "Leagues", url: "/leagues" },
        ])}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: locale === "zh" ? "联赛" : "Leagues" },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.leaguesEyebrow}
            title={seo.leaguesTitle}
            description={seo.leaguesDesc}
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock
              text={locale === "zh" ? "所有统计数据仅用于足球数据研究和教育分析。不构成投注建议。" : "All statistics are for football data research and educational analysis only. No betting recommendations."}
            />
          </>
        }
      >
        {items.length === 0 ? (
          <EmptyState
            title={seo.leaguesEmptyTitle}
            description={seo.leaguesEmptyDesc}
          />
        ) : (
          <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {items.map((l) => (
              <Link
                key={l.slug}
                href={`/leagues/${l.slug}`}
                className="block rounded-xl border border-ink-700 bg-ink-900 p-4 hover:border-accent-home"
              >
                <div className="mb-1 flex items-center justify-between">
                  <h3 className="text-base font-semibold text-ink-100">
                    {l.name}
                  </h3>
                  <span className="text-[11px] text-ink-400">
                    {l.country || ""}
                  </span>
                </div>
                <div className="text-xs text-ink-400">
                  {l.match_count} {seo.matchesUnit} · {l.team_count} {seo.teamsUnit} ·{" "}
                  {l.goal_count} {seo.goalsUnit} · {l.season_count} {seo.seasonsUnit}
                </div>
              </Link>
            ))}
          </section>
        )}
        <InternalLinkGrid
          title={seo.leaguesShortcuts}
          items={LEAGUE_SLUGS.map((slug) => ({
            label: slug,
            href: `/leagues/${slug}`,
          }))}
        />
      </SEOPageShell>
    </>
  );
}
