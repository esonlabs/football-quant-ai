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
import { GUIDES } from "@/lib/seo/content";
import { GUIDES_ZH } from "@/lib/seo/content.zh";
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
  title: "Guides and Explainers for Football Probability Modelling",
  description:
    "Long-form guides on football probability, xG, Elo, Poisson, Dixon-Coles, EV, Kelly, backtesting and model calibration. Original writing for data research and education.",
  path: "/guides",
  keywords: [
    "football probability guide",
    "xG explained",
    "Poisson football",
    "Elo football",
    "model backtesting",
  ],
});

export default function GuidesIndex() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const items = locale === "zh" ? GUIDES_ZH : GUIDES;
  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: "Guides", url: "/guides" },
        ])}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: "Guides" },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.guidesEyebrow}
            title={seo.guidesTitle}
            description={seo.guidesDesc}
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock />
          </>
        }
      >
        <section className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {items.map((g) => (
            <Link
              key={g.slug}
              href={`/guides/${g.slug}`}
              className="block rounded-xl border border-ink-700 bg-ink-900 p-4 hover:border-accent-home"
            >
              <h3 className="text-base font-semibold text-ink-100">
                {g.title}
              </h3>
              <p className="mt-1 text-xs text-ink-400">{g.description}</p>
              <div className="mt-2 text-[11px] uppercase tracking-wider text-ink-500">
                {g.category} · {g.readMinutes} {locale === "zh" ? "分钟阅读" : "min read"} · {locale === "zh" ? "更新于" : "updated"}{" "}
                {g.updated}
              </div>
            </Link>
          ))}
        </section>
      </SEOPageShell>
    </>
  );
}
