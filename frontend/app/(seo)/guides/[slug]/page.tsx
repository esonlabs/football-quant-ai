import { notFound } from "next/navigation";
import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { TableOfContents } from "@/components/seo/TableOfContents";
import { FAQSection } from "@/components/seo/FAQSection";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, articleLd, howToLd } from "@/lib/seo/jsonld";
import { GUIDES, findGuide } from "@/lib/seo/content";
import { GUIDES_ZH } from "@/lib/seo/content.zh";
import { GLOSSARY } from "@/lib/seo/glossary";
import { DICTS } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export async function generateStaticParams() {
  return GUIDES.map((g) => ({ slug: g.slug }));
}

interface Params {
  params: { slug: string };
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
  const g = (locale === "zh" ? GUIDES_ZH.find((x) => x.slug === params.slug) : undefined) || findGuide(params.slug);
  if (!g)
    return buildSeoMetadata({ title: locale === "zh" ? "找不到指南" : "Guide not found", noIndex: true });
  return buildSeoMetadata({
    title: g.title,
    description: g.description,
    path: `/guides/${g.slug}`,
    keywords: locale === "zh" ? [g.title, "足球数据分析", "指南"] : [g.title, "football analytics", "guide"],
    publishedTime: g.updated,
    modifiedTime: g.updated,
  });
}

export default function GuidePage({ params }: Params) {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const g = (locale === "zh" ? GUIDES_ZH.find((x) => x.slug === params.slug) : undefined) || findGuide(params.slug);
  if (!g) notFound();

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Guides", url: "/guides" },
            { name: g.title, url: `/guides/${g.slug}` },
          ]),
          articleLd({
            title: g.title,
            description: g.description,
            path: `/guides/${g.slug}`,
            dateModified: g.updated,
            datePublished: g.updated,
          }),
          howToLd({
            name: g.title,
            steps: g.sections.map((s) => ({
              name: s.heading,
              text: s.body,
            })),
            path: `/guides/${g.slug}`,
          }),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: "Guides", href: "/guides" },
              { label: g.title },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={`${g.category} · ${g.readMinutes} ${locale === "zh" ? "分钟" : "min"}`}
            title={g.title}
            description={g.description}
            meta={
              <span className="rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
                {seo.updated} {g.updated}
              </span>
            }
          />
        }
        sidebar={
          <>
            <TableOfContents
              items={g.sections.map((s) => ({
                id: s.heading.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
                label: s.heading,
              }))}
            />
            <SignupCTA />
            <DisclaimerBlock />
          </>
        }
      >
        {g.sections.map((s) => (
          <section
            key={s.heading}
            id={s.heading.toLowerCase().replace(/[^a-z0-9]+/g, "-")}
            className="rounded-xl border border-ink-700 bg-ink-900 p-5"
          >
            <h2 className="mb-2 text-base font-semibold text-ink-100">
              {s.heading}
            </h2>
            <p className="text-sm leading-relaxed text-ink-300">{s.body}</p>
          </section>
        ))}
        <FAQSection items={g.faq} />
        <RelatedLinks
          title="Related"
          links={g.related.map((r) => ({ label: r.label, href: r.href }))}
        />
        <section className="rounded-xl border border-ink-700 bg-gradient-to-br from-ink-900 to-ink-850 p-5 text-sm text-ink-200">
          <h2 className="text-base font-semibold text-ink-100">
            {seo.tryItNow}
          </h2>
          <p className="mt-1 text-ink-300">{g.cta.label}.</p>
          <Link
            href={g.cta.href}
            className="mt-3 inline-block rounded-md bg-accent-home px-3 py-1.5 text-sm text-white hover:bg-accent-homeGlow"
          >
            {g.cta.label}
          </Link>
        </section>
      </SEOPageShell>
    </>
  );
}
