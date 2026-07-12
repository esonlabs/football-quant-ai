import Link from "next/link";
import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { SEOPageShell } from "@/components/seo/SEOPageShell";
import { Breadcrumbs } from "@/components/seo/Breadcrumbs";
import { SEOHero } from "@/components/seo/SEOHero";
import { SignupCTA } from "@/components/seo/SignupCTA";
import { DisclaimerBlock } from "@/components/seo/DisclaimerBlock";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd } from "@/lib/seo/jsonld";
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
  title: "Free Football Probability and Betting Math Calculators",
  description:
    "Free interactive calculators for football data research: implied probability, overround, EV, Kelly, Elo and Poisson. Educational tools; not betting advice.",
  path: "/tools",
  keywords: [
    "implied probability calculator",
    "overround calculator",
    "EV calculator",
    "Kelly calculator",
    "Elo explainer",
    "Poisson score calculator",
  ],
});

export default function ToolsIndex() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const TOOLS = seo.toolsList;
  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: locale === "zh" ? "工具" : "Tools", url: "/tools" },
          ]),
          ...TOOLS.map((t) =>
            softwareApplicationLd({
              name: t.title,
              description: t.desc,
              path: t.href,
              category: "UtilitiesApplication",
            }),
          ),
        ]}
      />
      <SEOPageShell
        breadcrumbs={
          <Breadcrumbs
            items={[
              { label: seo.home, href: "/" },
              { label: locale === "zh" ? "工具" : "Tools" },
            ]}
          />
        }
        hero={
          <SEOHero
            eyebrow={seo.toolsEyebrow}
            title={seo.toolsTitle}
            description={seo.toolsDesc}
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
          {TOOLS.map((t) => (
            <Link
              key={t.href}
              href={t.href}
              className="block rounded-xl border border-ink-700 bg-ink-900 p-4 hover:border-accent-home"
            >
              <h3 className="text-sm font-semibold text-ink-100">{t.title}</h3>
              <p className="mt-1 text-xs text-ink-400">{t.desc}</p>
            </Link>
          ))}
        </section>
      </SEOPageShell>
    </>
  );
}
