import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd } from "@/lib/seo/jsonld";
import { getSeoTeams } from "@/lib/api";
import { EmptyState } from "@/components/EmptyState";
import { LEAGUE_SLUGS } from "@/lib/seo/sitemap";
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
  title: "Football Teams Match Data, Recent Form and Statistics",
  description:
    "Team-level match data, recent form, home and away splits and Elo ratings for football clubs in the major European leagues. Pages are generated from the open dataset, not invented.",
  path: "/teams",
  keywords: ["football teams", "team statistics", "team form", "Elo rating"],
});

export default async function TeamsIndex({
  searchParams,
}: {
  searchParams?: { competition?: string; q?: string };
}) {
  const params: { competition?: string; search?: string; limit?: number } = {
    limit: 240,
  };
  if (searchParams?.competition)
    params.competition = searchParams.competition;
  if (searchParams?.q) params.search = searchParams.q;
  const teams = await getSeoTeams(params).catch(() => null);
  const items = teams?.items || [];
  const locale = detectLocale();
  const seo = DICTS[locale].seo;

  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: seo.teams, url: "/teams" },
        ])}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.teams },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.teams}
            title={locale === "zh" ? "球队" : "Football Teams"}
            description={
              locale === "zh"
                ? "浏览由开放数据集生成的球队页。每页展示比赛场次、近期状态、主客分场次,以及 Elo 评分。"
                : "Browse team-level pages generated from the open dataset. Each page shows match counts, recent form, home and away splits, and Elo when available."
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
        <form
          method="get"
          className="flex flex-wrap items-center gap-2 rounded-xl border border-ink-700 bg-ink-900 p-3"
        >
          <label className="text-xs text-ink-400">{seo.filterByLeague}</label>
          <select
            name="competition"
            defaultValue={searchParams?.competition || ""}
            className="rounded-md border border-ink-700 bg-ink-850 px-2 py-1 text-sm text-ink-200"
          >
            <option value="">{seo.all}</option>
            {LEAGUE_SLUGS.map((slug) => (
              <option key={slug} value={slug}>
                {slug}
              </option>
            ))}
          </select>
          <input
            type="text"
            name="q"
            defaultValue={searchParams?.q || ""}
            placeholder={seo.searchTeamName}
            className="rounded-md border border-ink-700 bg-ink-850 px-2 py-1 text-sm text-ink-200"
          />
          <button
            type="submit"
            className="rounded-md bg-accent-home px-3 py-1 text-sm text-white hover:bg-accent-homeGlow"
          >
            {seo.apply}
          </button>
        </form>
        {items.length === 0 ? (
          <EmptyState
            title={seo.noTeamsMatchFilter}
            description={seo.tryDifferentLeague}
          />
        ) : (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-3">
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
              {items.map((t) => (
                <li key={t.slug}>
                  <Link
                    href={`/teams/${t.slug}`}
                    className="block rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-200 hover:border-accent-home"
                  >
                    <div className="font-medium">{t.name}</div>
                    <div className="text-[11px] text-ink-400">
                      {t.competition || "—"} · {t.match_count} {seo.matches}
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </SEOPageShell>
    </>
  );
}
