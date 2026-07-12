import { notFound } from "next/navigation";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, sportsEventLd } from "@/lib/seo/jsonld";
import { WORLDCUP_YEARS } from "@/lib/seo/sitemap";
import { getSeoWorldcup } from "@/lib/api";
import { slugifyTeamName } from "@/lib/seo/slug";
import { DICTS } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";
import Link from "next/link";

export const dynamic = "force-dynamic";

export async function generateStaticParams() {
  return WORLDCUP_YEARS.map((y) => ({ year: String(y) }));
}

interface Params {
  params: { year: string };
}

function isValidYear(year: string): number | null {
  const n = Number(year);
  if (!Number.isInteger(n) || n < 1930 || n > 2030) return null;
  return n;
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
  const year = isValidYear(params.year);
  if (!year) return buildSeoMetadata({ title: "World Cup Edition", path: "/world-cup", noIndex: true });
  return buildSeoMetadata({
    title: `${year} FIFA World Cup Match Data and Statistics`,
    description: `Match data, results and tournament structure for the ${year} FIFA World Cup. For football data research; results are not available until matches are played.`,
    path: `/world-cup/${year}`,
    keywords: [`${year} World Cup`, "World Cup data", "World Cup statistics"],
  });
}

export default async function WorldCupYearPage({ params }: Params) {
  const year = isValidYear(params.year);
  if (!year) notFound();
  const wc = await getSeoWorldcup().catch(() => null);
  const edition = wc?.items.find((i) => i.year === year) || null;
  const recentYears = WORLDCUP_YEARS.filter(
    (y) => Math.abs(y - year) <= 6 && y !== year,
  )
    .sort((a, b) => a - b)
    .slice(0, 6);
  const locale = detectLocale();
  const seo = DICTS[locale].seo;

  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: seo.worldCupHome, url: "/world-cup" },
          { name: String(year), url: `/world-cup/${year}` },
        ])}
      />
      {edition && (
        <JsonLd
          data={sportsEventLd({
            name: `${year} FIFA World Cup`,
            homeTeam: seo.groupStage,
            awayTeam: seo.knockout,
            startDate: `${year}-01-01`,
            competition: "FIFA World Cup",
            path: `/world-cup/${year}`,
          })}
        />
      )}
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.worldCupHome, href: "/world-cup" },
              { label: String(year) },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={edition?.has_results ? seo.finalResults : seo.scheduleOnly}
            title={`${year} FIFA World Cup`}
            description={
              edition?.has_results
                ? `${year} ${locale === "zh" ? "届" : "edition"} ${locale === "zh" ? "逐场结果与汇总统计。" : "match-level results and aggregate statistics."}`
                : `${year} ${locale === "zh" ? "世界杯结果尚不可用。本页仅展示当前可用的赛程或球队信息。" : `World Cup results are not available yet. This page only shows currently available schedule or team information.`}`
            }
            meta={
              <>
                {edition && (
                  <>
                    <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                      {seo.matches}: {edition.match_count}
                    </span>
                    <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                      {seo.goals}: {edition.goal_count}
                    </span>
                    {edition.champion && (
                      <span className="rounded-full border border-emerald-700 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300">
                        {seo.champion}: {edition.champion}
                      </span>
                    )}
                    {edition.host && (
                      <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                        {seo.host}: {edition.host}
                      </span>
                    )}
                  </>
                )}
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
        {!edition ? (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
            {year} {seo.resultsNotAvailableYet}。{seo.noDataIngested}
          </section>
        ) : !edition.has_results ? (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
            {year} {seo.resultsNotAvailableYet}。
            {locale === "zh"
              ? "本页仅展示当前可用的赛程或球队信息。我们绝不伪造未比赛的结果。"
              : "This page only shows currently available schedule or team information. We do not fabricate unplayed results."}
          </section>
        ) : (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
            {seo.detailedMatchListHint}
          </section>
        )}
        <RelatedLinks
          title={seo.otherEditions}
          links={recentYears.map((y) => ({
            label: `${y} World Cup`,
            href: `/world-cup/${y}`,
            hint:
              wc?.items.find((i) => i.year === y)?.has_results
                ? seo.resultsAvailable
                : seo.scheduleOnly,
          }))}
        />
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-4 text-xs text-ink-400">
          <strong>{seo.disclaimer}:</strong> {seo.wc2026Note}
        </section>
        <p className="text-xs text-ink-500">
          {seo.slugReference}: <Link className="underline" href="/world-cup">/world-cup</Link>
          {edition && (
            <>
              {" "}· {slugifyTeamName(edition.champion || seo.tbd)} {locale === "zh" ? "链接尚未为未比赛届次生成" : "link not yet generated for unplayed editions."}
            </>
          )}
        </p>
      </SEOPageShell>
    </>
  );
}
