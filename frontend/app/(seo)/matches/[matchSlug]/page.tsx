import { notFound } from "next/navigation";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { HeadToHeadTable } from "@/components/seo/HeadToHeadTable";
import { MatchPreviewCard } from "@/components/seo/MatchPreviewCard";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, sportsEventLd } from "@/lib/seo/jsonld";
import { getSeoMatchPreview } from "@/lib/api";
import { DICTS } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

interface Params {
  params: { matchSlug: string };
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

function parseMatchSlug(slug: string): {
  home: string;
  away: string;
  date: string | null;
} {
  // slug 格式: home-vs-away-YYYY-MM-DD
  const parts = slug.split("-vs-");
  if (parts.length !== 2) return { home: "", away: "", date: null };
  const home = parts[0];
  const lastDash = parts[1].lastIndexOf("-");
  if (lastDash < 0) return { home, away: parts[1], date: null };
  const dateCandidate = parts[1].slice(lastDash + 1);
  if (/^\d{4}-\d{2}-\d{2}$/.test(dateCandidate)) {
    return {
      home,
      away: parts[1].slice(0, lastDash),
      date: dateCandidate,
    };
  }
  return { home, away: parts[1], date: null };
}

export async function generateMetadata({ params }: Params) {
  const p = parseMatchSlug(params.matchSlug);
  return buildSeoMetadata({
    title: `${p.home.replace(/-/g, " ")} vs ${p.away.replace(
      /-/g,
      " ",
    )} Match Preview and Statistics`,
    description: `Match preview and historical statistics for ${
      p.home.replace(/-/g, " ")
    } vs ${p.away.replace(
      /-/g,
      " ",
    )}. Includes head-to-head meetings and recent form. For football data research.`,
    path: `/matches/${params.matchSlug}`,
    keywords: [
      `${p.home.replace(/-/g, " ")} vs ${p.away.replace(/-/g, " ")}`,
      "match preview",
    ],
  });
}

export default async function MatchPreviewPage({ params }: Params) {
  const data = await getSeoMatchPreview(params.matchSlug).catch(() => null);
  if (!data) notFound();
  const m = data.match;
  const hasResult = m.home_goals != null && m.away_goals != null;
  const locale = detectLocale();
  const seo = DICTS[locale].seo;

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: seo.matchesNav, url: "/matches" },
            { name: `${m.home} vs ${m.away}`, url: `/matches/${params.matchSlug}` },
          ]),
          sportsEventLd({
            name: `${m.home} vs ${m.away}`,
            homeTeam: m.home,
            awayTeam: m.away,
            startDate: m.date,
            competition: m.competition || undefined,
            path: `/matches/${params.matchSlug}`,
          }),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.matchesNav, href: "/matches" },
              { label: `${m.home} vs ${m.away}` },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={m.competition || seo.match}
            title={`${m.home} vs ${m.away}`}
            description={
              hasResult
                ? locale === "zh"
                  ? `${seo.finalResult}：${m.home_goals} - ${m.away_goals}。${seo.dataQuality}：${data.data_quality}。`
                  : `Final result: ${m.home_goals} - ${m.away_goals}. Data quality: ${data.data_quality}.`
                : locale === "zh"
                  ? "仅比赛预告。完整模型分析对登录用户开放。"
                  : "Match preview only. The full model-based analysis is available to signed-in users."
            }
            meta={
              <>
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {m.date?.slice(0, 10) || "TBD"}
                </span>
                {m.status && (
                  <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                    {m.status}
                  </span>
                )}
                <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                  {seo.dataQuality}: {data.data_quality}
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
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
            {seo.headToHead}
          </h2>
          <HeadToHeadTable
            home={m.home}
            away={m.away}
            matches={data.head_to_head.map((h) => ({
              date: h.date,
              competition: m.competition,
              home: h.home,
              away: h.away,
              home_goals: h.home_goals,
              away_goals: h.away_goals,
            }))}
          />
        </section>
        {data.home_recent.length > 0 && (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
              {m.home} {seo.homeTeamRecent}
            </h2>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {data.home_recent.slice(0, 6).map((rm, idx) => (
                <MatchPreviewCard
                  key={idx}
                  m={{
                    home: rm.home,
                    away: rm.away,
                    date: rm.date,
                    competition: m.competition,
                    home_goals: rm.home_goals,
                    away_goals: rm.away_goals,
                  }}
                />
              ))}
            </div>
          </section>
        )}
        {data.away_recent.length > 0 && (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
              {m.away} {seo.awayTeamRecent}
            </h2>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {data.away_recent.slice(0, 6).map((rm, idx) => (
                <MatchPreviewCard
                  key={idx}
                  m={{
                    home: rm.home,
                    away: rm.away,
                    date: rm.date,
                    competition: m.competition,
                    home_goals: rm.home_goals,
                    away_goals: rm.away_goals,
                  }}
                />
              ))}
            </div>
          </section>
        )}
        <RelatedLinks
          title={seo.toolsAndRelated}
          links={[
            { label: seo.runFullPrediction, href: "/predict" },
            {
              label: `${m.home} ${locale === "zh" ? "页" : "page"}`,
              href: `/teams/${m.home_slug}`,
            },
            {
              label: `${m.away} ${locale === "zh" ? "页" : "page"}`,
              href: `/teams/${m.away_slug}`,
            },
            {
              label: (seo.toolsList || [])[0]?.title || "Implied Probability Calculator",
              href: "/tools/implied-probability",
            },
          ]}
        />
      </SEOPageShell>
    </>
  );
}
