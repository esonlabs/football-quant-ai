import { notFound } from "next/navigation";
import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { FAQSection } from "@/components/seo/FAQSection";
import { RelatedLinks } from "@/components/seo/RelatedLinks";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, howToLd } from "@/lib/seo/jsonld";
import { GLOSSARY, findTerm } from "@/lib/seo/glossary";
import { GLOSSARY_ZH, findTermZh } from "@/lib/seo/glossary.zh";
import { DICTS } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export async function generateStaticParams() {
  return GLOSSARY.map((t) => ({ termSlug: t.slug }));
}

interface Params {
  params: { termSlug: string };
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
  const t = findTerm(params.termSlug);
  if (!t) return buildSeoMetadata({ title: "Term not found", noIndex: true });
  return buildSeoMetadata({
    title: `${t.title}: Definition, Formula and Risk Notes`,
    description: `${t.summary} ${t.why}`,
    path: `/tools/football-glossary/${t.slug}`,
    keywords: [t.title, "football analytics", "definition"],
  });
}

export default function GlossaryTermPage({ params }: Params) {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const t = locale === "zh" ? findTermZh(params.termSlug) : findTerm(params.termSlug);
  if (!t) notFound();
  // Use Chinese glossary's related array for cross-linking in zh mode
  const relatedSlugs = t.related;
  const related = relatedSlugs
    .map((slug) => (locale === "zh" ? GLOSSARY_ZH.find((x) => x.slug === slug) : GLOSSARY.find((x) => x.slug === slug)))
    .filter(Boolean) as Array<{ slug: string; title: string }>;

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: "Football Glossary", url: "/tools/football-glossary" },
            { name: t.title, url: `/tools/football-glossary/${t.slug}` },
          ]),
          howToLd({
            name: `How to use ${t.title}`,
            steps: [
              {
                name: seo.whyItMatters,
                text: t.why,
              },
              {
                name: seo.howWeUseIt,
                text: t.usage,
              },
            ],
            path: `/tools/football-glossary/${t.slug}`,
          }),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: "Tools", href: "/tools" },
              {
                label: seo.glossaryTitle,
                href: "/tools/football-glossary",
              },
              { label: t.title },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={t.category}
            title={t.title}
            description={t.summary}
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock />
          </>
        }
      >
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm leading-relaxed text-ink-200">
          <h2 id="why" className="mb-2 text-base font-semibold text-ink-100">
            {seo.whyItMatters}
          </h2>
          <p className="text-ink-300">{t.why}</p>
        </section>
        {t.formula && (
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm leading-relaxed text-ink-200">
            <h2 id="formula" className="mb-2 text-base font-semibold text-ink-100">
              {seo.formula}
            </h2>
            <pre className="overflow-x-auto rounded-md border border-ink-700 bg-ink-850 p-3 text-xs text-ink-100">
              {t.formula}
            </pre>
          </section>
        )}
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm leading-relaxed text-ink-200">
          <h2 id="usage" className="mb-2 text-base font-semibold text-ink-100">
            {seo.howWeUseIt}
          </h2>
          <p className="text-ink-300">{t.usage}</p>
        </section>
        <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm leading-relaxed text-ink-200">
          <h2 id="risk" className="mb-2 text-base font-semibold text-ink-100">
            {seo.riskLimitations}
          </h2>
          <p className="text-ink-300">{t.risk}</p>
        </section>
        <FAQSection
          items={[
            {
              q: `${seo.whatIs} ${t.title}?`,
              a: t.summary,
            },
            {
              q: seo.howShouldIUse,
              a: t.usage,
            },
            {
              q: seo.mainLimitation,
              a: t.risk,
            },
          ]}
        />
        {related.length > 0 && (
          <RelatedLinks
            title={seo.relatedTerms}
            links={related.map((r) => ({
              label: r.title,
              href: `/tools/football-glossary/${r.slug}`,
            }))}
          />
        )}
        <p className="text-[11px] text-ink-500">
          {seo.seeAlso}: <Link className="underline" href="/guides">Guides</Link> ·{" "}
          <Link className="underline" href="/tools">{seo.allTools}</Link>
        </p>
      </SEOPageShell>
    </>
  );
}
