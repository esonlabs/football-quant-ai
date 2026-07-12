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
import { GLOSSARY } from "@/lib/seo/glossary";
import { GLOSSARY_ZH } from "@/lib/seo/glossary.zh";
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
  title: "Football Glossary: xG, xT, Elo, Poisson, EV, Kelly",
  description:
    "Plain-language definitions and formulas for the most common football analytics terms: xG, xT, Elo, Poisson, Dixon-Coles, EV, Kelly, calibration, backtesting and more.",
  path: "/tools/football-glossary",
  keywords: [
    "football glossary",
    "xG definition",
    "Elo football",
    "Poisson model",
    "EV meaning",
  ],
});

export default function GlossaryIndex() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const items = locale === "zh" ? GLOSSARY_ZH : GLOSSARY;
  const grouped = items.reduce<Record<string, typeof items>>((acc, t) => {
    acc[t.category] = acc[t.category] || [];
    acc[t.category].push(t);
    return acc;
  }, {});
  return (
    <>
      <JsonLd
        data={breadcrumbLd([
          { name: seo.home, url: "/" },
          { name: "Tools", url: "/tools" },
          { name: "Football Glossary", url: "/tools/football-glossary" },
        ])}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: "Tools", href: "/tools" },
              { label: "Football Glossary" },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.glossaryEyebrow}
            title={seo.glossaryTitle}
            description={seo.glossaryDesc}
          />
        }
        sidebar={
          <>
            <SignupCTA />
            <DisclaimerBlock />
          </>
        }
      >
        {Object.entries(grouped).map(([cat, catItems]) => (
          <section
            key={cat}
            className="rounded-xl border border-ink-700 bg-ink-900 p-5"
          >
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
              {cat}
            </h2>
            <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {catItems.map((t) => (
                <li key={t.slug}>
                  <Link
                    href={`/tools/football-glossary/${t.slug}`}
                    className="block rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-200 hover:border-accent-home"
                  >
                    <div className="font-medium">{t.title}</div>
                    <div className="text-[11px] text-ink-400">{t.summary}</div>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </SEOPageShell>
    </>
  );
}
