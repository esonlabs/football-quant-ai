import { notFound } from "next/navigation";
import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { TeamStatsCard } from "@/components/seo/TeamStatsCard";
import { MatchPreviewCard } from "@/components/seo/MatchPreviewCard";
import { InternalLinkGrid } from "@/components/seo/InternalLinkGrid";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, sportsTeamLd } from "@/lib/seo/jsonld";
import { slugifyTeamName, unslugifyTeamName } from "@/lib/seo/slug";
import { getSeoTeam, getSeoTeams } from "@/lib/api";
import { DICTS } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

interface Params {
  params: { teamSlug: string };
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
  const rawName = unslugifyTeamName(params.teamSlug);
  const name = translateName(rawName, locale);
  const title = locale === "zh"
    ? `${name}球队数据、近期状态与比赛`
    : `${name} Team Stats, Recent Form and Match Data`;
  const description = locale === "zh"
    ? `${name}球队比赛数据、近期状态、主客场战绩表现和 Elo 评分。源于足球数据研究开放数据集。`
    : `${name} match data, recent form, home and away performance and Elo rating. Generated from the open dataset for football data research.`;
  return buildSeoMetadata({
    title,
    description,
    path: `/teams/${params.teamSlug}`,
    keywords: [`${name}`, `${name} stats`, `${name} form`, `${name} Elo`],
  });
}

export default async function TeamDetail({ params }: Params) {
  const team = await getSeoTeam(params.teamSlug).catch(() => null);
  if (!team) notFound();
  const locale = detectLocale();
  const name = translateName(team.team.name, locale);
  const sameLeague = await getSeoTeams({
    competition: team.team.competition_slug || undefined,
    limit: 10,
  }).catch(() => null);
  const sibling = (sameLeague?.items || [])
    .filter((t) => t.slug !== team.team.slug)
    .slice(0, 8);
  const seo = DICTS[locale].seo;

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: seo.teams, url: "/teams" },
            { name, url: `/teams/${params.teamSlug}` },
          ]),
          sportsTeamLd({
            name,
            slug: params.teamSlug,
            league: translateName(team.team.competition, locale) || undefined,
          }),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.teams, href: "/teams" },
              { label: name },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={translateName(team.team.competition, locale) || seo.team}
            title={`${name} ${locale === "zh" ? "球队数据、近期状态与比赛" : "Team Stats, Recent Form and Match Data"}`}
            description={
              locale === "zh"
                ? `${name} 逐场比赛数据。近期状态、主客分场次表现,以及 Elo 评分(若可用)。所有数字均来自开放数据集。`
                : `Match-level data for ${name}. Recent form, home and away splits, and Elo when available. All figures are derived from the open dataset.`
            }
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock />
          </>
        }
      >
        {team.stats ? (
          <TeamStatsCard team={team.stats} locale={locale} />
        ) : (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
            {seo.noSufficientData} {name} {locale === "zh" ? "在当前数据库中" : "in the current database"}。
          </section>
        )}
        {team.recent_matches.length > 0 && (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
              {seo.recentMatches}
            </h2>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {team.recent_matches.slice(0, 12).map((m, idx) => (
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
                  }}
                />
              ))}
            </div>
          </section>
        )}
        {team.common_opponents.length > 0 && (
          <RelatedLinks
            title={seo.commonOpponents}
            links={team.common_opponents.map((o) => ({
              label: translateName(o.name, locale),
              href: `/teams/${o.slug}`,
              hint: `${o.matches} ${seo.sharedMatches}`,
            }))}
            locale={locale}
          />
        )}
        {sibling.length > 0 && (
          <InternalLinkGrid
            title={`${seo.otherTeamsInDataset}（${translateName(team.team.competition, locale) || ""}）`}
            items={sibling.map((t) => ({
              label: translateName(t.name, locale),
              href: `/teams/${t.slug}`,
            }))}
          />
        )}
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-4 text-xs text-ink-400">
          <p>
            {seo.lookingForH2H}{" "}
            <Link
              href={`/compare/${params.teamSlug}/arsenal`}
              className="text-accent-homeGlow underline"
            >
              {name} vs {translateName("Arsenal", locale)}
            </Link>{" "}
            （{seo.teamLabelLink}）。
          </p>
        </section>
        <p className="text-[11px] text-ink-500">
          Slug: <code>{slugifyTeamName(name)}</code>
        </p>
      </SEOPageShell>
    </>
  );
}
