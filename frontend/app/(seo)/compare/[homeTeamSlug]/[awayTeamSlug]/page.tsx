import { notFound } from "next/navigation";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { HeadToHeadTable } from "@/components/seo/HeadToHeadTable";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd } from "@/lib/seo/jsonld";
import { unslugifyTeamName } from "@/lib/seo/slug";
import { getSeoCompare } from "@/lib/api";
import { DICTS } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

interface Params {
  params: { homeTeamSlug: string; awayTeamSlug: string };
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
  const rawH = unslugifyTeamName(params.homeTeamSlug);
  const rawA = unslugifyTeamName(params.awayTeamSlug);
  const h = translateName(rawH, locale);
  const a = translateName(rawA, locale);
  const title = locale === "zh"
    ? `${h} vs ${a} 历史交锋数据与比赛历史`
    : `${h} vs ${a} Head-to-Head Stats and Match History`;
  const description = locale === "zh"
    ? `${h} 与 ${a} 的历史交锋数据统计、近期交战记录以及交锋历史列表。源自开放数据集，缺失数据将明确展示。`
    : `Head-to-head statistics, recent meetings and historical match list for ${h} vs ${a}. Generated from the open dataset; missing data is shown explicitly.`;
  return buildSeoMetadata({
    title,
    description,
    path: `/compare/${params.homeTeamSlug}/${params.awayTeamSlug}`,
    keywords: [`${h} vs ${a}`, "head to head", "H2H stats"],
  });
}

export default async function ComparePage({ params }: Params) {
  const data = await getSeoCompare(
    params.homeTeamSlug,
    params.awayTeamSlug,
  ).catch(() => null);
  if (!data) notFound();
  const locale = detectLocale();
  const home = translateName(data.home.name || unslugifyTeamName(params.homeTeamSlug), locale);
  const away = translateName(data.away.name || unslugifyTeamName(params.awayTeamSlug), locale);
  const seo = DICTS[locale].seo;

  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: seo.teams, url: "/teams" },
          { name: home, url: `/teams/${params.homeTeamSlug}` },
          {
            name: away,
            url: `/teams/${params.awayTeamSlug}`,
          },
          {
            name: locale === "zh" ? "对比" : "Compare",
            url: `/compare/${params.homeTeamSlug}/${params.awayTeamSlug}`,
          },
        ])}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: seo.teams, href: "/teams" },
              { label: home, href: `/teams/${params.homeTeamSlug}` },
              { label: `vs ${away}` },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.headToHead}
            title={`${home} vs ${away} ${locale === "zh" ? "历史交锋数据" : "Head-to-Head Stats and Match History"}`}
            description={
              data.available
                ? locale === "zh"
                  ? `${home} 与 ${away} 的历史交锋汇总：${seo.totalMeetings}`
                  : `Historical meeting summary for ${home} and ${away}. Total meetings, win / draw / loss distribution, and recent score list.`
                : locale === "zh"
                  ? "数据库中暂无可用的两队历史交锋数据。"
                  : "No sufficient head-to-head data is available for these teams in the current database."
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
        {data.available && data.head_to_head.length > 0 ? (
          <HeadToHeadTable
            home={home}
            away={away}
            matches={data.head_to_head.map((m: {
              date: string;
              competition: string | null;
              home: string;
              away: string;
              home_goals: number | null;
              away_goals: number | null;
            }) => ({
              date: m.date,
              competition: translateName(m.competition, locale),
              home: translateName(m.home, locale),
              away: translateName(m.away, locale),
              home_goals: m.home_goals,
              away_goals: m.away_goals,
            }))}
            locale={locale}
          />
        ) : (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
            {seo.noH2H}
          </section>
        )}
        <RelatedLinks
          title={seo.relatedActions}
          links={[
            { label: `${seo.predictMatch} ${home} vs ${away}`, href: "/predict" },
            { label: (seo.toolsList || [])[0]?.title || "Implied Probability Calculator", href: "/tools/implied-probability" },
            { label: (seo.toolsList || [])[3]?.title || "Kelly Calculator", href: "/tools/kelly-calculator" },
          ]}
          locale={locale}
        />
      </SEOPageShell>
    </>
  );
}
