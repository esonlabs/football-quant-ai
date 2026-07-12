import { notFound } from "next/navigation";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { LeagueStatsCard } from "@/components/seo/LeagueStatsCard";
import { MatchPreviewCard } from "@/components/seo/MatchPreviewCard";
import { InternalLinkGrid } from "@/components/seo/InternalLinkGrid";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, datasetLd } from "@/lib/seo/jsonld";
import { LEAGUE_SLUGS } from "@/lib/seo/sitemap";
import { getSeoLeagues, getSeoMatches } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { DICTS } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export async function generateStaticParams() {
  return LEAGUE_SLUGS.map((slug) => ({ leagueSlug: slug }));
}

interface Params {
  params: { leagueSlug: string };
}

function detectLocale(): Locale {
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh" || v === "en") return v;
  } catch {
    // ignore
  }
  return "en";
}

export async function generateMetadata({ params }: Params) {
  const locale = detectLocale();
  const leagues = await getSeoLeagues().catch(() => null);
  const league = leagues?.items.find((l: { slug: string }) => l.slug === params.leagueSlug);
  const rawName = league?.name || params.leagueSlug.replace(/-/g, " ");
  const name = translateName(rawName, locale);
  const title = locale === "zh"
    ? `${name}比赛数据、球队统计与概率工具`
    : `${name} Match Data, Team Stats and Probability Tools`;
  const description = locale === "zh"
    ? `${name}比赛数据、球队列表、1X2概率分布以及免费概率计算工具。仅用于足球数据研究和教育分析。`
    : `Match data, team list, 1X2 distribution and free probability tools for ${name}. For football data research and educational analysis.`;
  return buildSeoMetadata({
    title,
    description,
    path: `/leagues/${params.leagueSlug}`,
    keywords: [
      `${name} data`,
      `${name} statistics`,
      `${name} teams`,
      "league data",
    ],
  });
}

export default async function LeagueDetail({ params }: Params) {
  const [leagues, matches] = await Promise.allSettled([
    getSeoLeagues(),
    getSeoMatches({ competition: params.leagueSlug, limit: 24 }),
  ]);
  if (leagues.status !== "fulfilled") notFound();
  const league = leagues.value.items.find(
    (l) => l.slug === params.leagueSlug,
  );
  if (!league) notFound();
  const recent =
    matches.status === "fulfilled" ? matches.value.items : [];
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const relatedTools = (seo.toolsList || []).slice(0, 4);

  const translatedName = translateName(league.name, locale);
  const translatedCountry = translateName(league.country, locale);

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: locale === "zh" ? "联赛" : "Leagues", url: "/leagues" },
            { name: translatedName, url: `/leagues/${league.slug}` },
          ]),
          datasetLd({
            name: `${translatedName} match dataset`,
            description: `Aggregated match data for ${translatedName} from the Football Quant AI open dataset.`,
            path: `/leagues/${league.slug}`,
          }),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: locale === "zh" ? "联赛" : "Leagues", href: "/leagues" },
              { label: translatedName },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={translatedCountry || seo.league}
            title={`${translatedName} ${locale === "zh" ? "比赛数据、球队统计与概率工具" : "Match Data, Team Stats and Probability Tools"}`}
            description={
              locale === "zh"
                ? `${translatedName} 比赛数据：${league.match_count} ${seo.matchesCount}、${league.team_count} ${seo.teamsCount}、${league.goal_count} ${seo.goalsCount},${seo.dataWindow}。${seo.dataWindowSuffix}`
                : `Match data for ${league.name}: ${league.match_count} matches, ${league.team_count} teams and ${league.goal_count} goals in the available coverage window. All statistics are for football data research and educational analysis only.`
            }
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock
              text={locale === "zh"
                ? "所有统计数据仅用于足球数据研究与教育分析。本页为信息性内容,非投注建议。"
                : "All statistics are for football data research and educational analysis only. This page is informational, not a betting recommendation."}
            />
          </>
        }
      >
        <LeagueStatsCard
          league={{
            matches: league.match_count,
            teams: league.team_count,
            goals: league.goal_count,
            home_win_pct: league.home_win_pct,
            draw_pct: league.draw_pct,
            away_win_pct: league.away_win_pct,
            seasons: league.seasons,
          }}
          locale={locale}
        />
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
            {seo.recentMatches}
          </h2>
          {recent.length === 0 ? (
            <EmptyState
              title={seo.noMatchesAvailable}
              description={seo.noMatchesReturned}
            />
          ) : (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {recent.map((m, idx) => (
                <MatchPreviewCard
                  key={m.id ?? `${m.date}-${m.home}-${m.away}-${idx}`}
                  m={{
                    id: m.id,
                    home: translateName(m.home, locale),
                    away: translateName(m.away, locale),
                    date: m.date,
                    competition: translateName(m.competition, locale),
                    home_goals: m.home_goals,
                    away_goals: m.away_goals,
                    status: m.status,
                  }}
                />
              ))}
            </div>
          )}
        </section>
        <RelatedLinks
          title={seo.relatedTools}
          links={relatedTools.map((t) => ({ label: t.title, href: t.href }))}
          locale={locale}
        />
        <InternalLinkGrid
          title={seo.browseOtherLeagues}
          items={LEAGUE_SLUGS.filter((s) => s !== params.leagueSlug).map(
            (slug) => ({ label: slug, href: `/leagues/${slug}` }),
          )}
        />
      </SEOPageShell>
    </>
  );
}
