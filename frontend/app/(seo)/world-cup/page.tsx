import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { InternalLinkGrid } from "@/components/seo/InternalLinkGrid";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { webSiteLd, organizationLd, breadcrumbLd } from "@/lib/seo/jsonld";
import { WORLDCUP_YEARS } from "@/lib/seo/sitemap";
import { getSeoWorldcup } from "@/lib/api";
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
  title: "World Cup Historical Match Data and Statistics",
  description:
    "Explore FIFA World Cup match data from 1930 to the latest available edition. Match-level statistics, goal counts, knockout rounds and data quality notes for football data research.",
  path: "/world-cup",
  keywords: [
    "World Cup data",
    "FIFA World Cup statistics",
    "World Cup match history",
    "World Cup research",
  ],
});

export default async function WorldCupIndex() {
  const wc = await getSeoWorldcup().catch(() => null);
  const items = wc?.items || [];
  const totalMatches = items.reduce(
    (s, it) => s + (it.match_count || 0),
    0,
  );
  const totalGoals = items.reduce(
    (s, it) => s + (it.goal_count || 0),
    0,
  );
  const available = items.filter((it) => it.has_results).length;
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  return (
    <>
      <JsonLd
        data={[
          webSiteLd({ searchPath: "/world-cup" }),
          organizationLd(),
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: seo.worldCupHome, url: "/world-cup" },
          ]),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.worldCupHome },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.worldCupEyebrow}
            title={seo.worldCupTitle}
            description={seo.worldCupDesc}
            meta={
              <>
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {seo.worldCupEditionsCount}: {items.length}
                </span>
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {seo.worldCupTotalMatches}: {totalMatches}
                </span>
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {seo.worldCupTotalGoals}: {totalGoals}
                </span>
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {seo.worldCupEditionsWithResults}: {available}
                </span>
              </>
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
        {items.length === 0 ? (
          <EmptyState
            title={seo.worldCupEmptyTitle}
            description={seo.worldCupEmptyDesc}
          />
        ) : (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
            <h2 className="mb-3 text-base font-semibold text-ink-100">
              {seo.worldCupEditions}
            </h2>
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
              {WORLDCUP_YEARS.map((y) => {
                const it = items.find((i) => i.year === y);
                return (
                  <li key={y}>
                    <Link
                      href={`/world-cup/${y}`}
                      className="flex flex-col gap-0.5 rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-200 hover:border-accent-home"
                    >
                      <span className="font-semibold">{y}</span>
                      <span className="text-[11px] text-ink-400">
                        {it
                          ? `${it.match_count} ${seo.matchesUnit} · ${it.goal_count} ${seo.goalsUnit}`
                          : seo.worldCupNoData}
                      </span>
                      {it?.champion && (
                        <span className="text-[11px] text-accent-homeGlow">
                          {seo.worldCupChampion}: {it.champion}
                        </span>
                      )}
                      {it && !it.has_results && (
                        <span className="text-[11px] text-amber-300">
                          {seo.worldCupScheduleOnly}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        )}
        <InternalLinkGrid
          title={seo.exploreRelated}
          items={[
            { label: "Top 5 European leagues", href: "/leagues" },
            { label: "All teams", href: "/teams" },
            { label: seo.freeTools, href: "/tools" },
            { label: "Football glossary", href: "/tools/football-glossary" },
            { label: "Guides and explainers", href: "/guides" },
            { label: "Try a free prediction", href: "/free-football-prediction-tool" },
          ]}
        />
      </SEOPageShell>
    </>
  );
}
