import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import ImpliedProbabilityClient from "./ImpliedProbabilityClient";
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
  title: "Implied Probability Calculator for Football Odds",
  description:
    "Convert decimal odds to raw and normalised implied probability. See the overround, market margin and how bookmaker prices relate to true probability for football data research.",
  path: "/tools/implied-probability",
  keywords: [
    "implied probability calculator",
    "decimal odds to probability",
    "overround",
    "market margin",
  ],
});

export default function ImpliedProbabilityPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [
    { q: seo.impliedFaq1Q, a: seo.impliedFaq1A },
    { q: seo.impliedFaq2Q, a: seo.impliedFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            {
              name: seo.toolImpliedTitle,
              url: "/tools/implied-probability",
            },
          ]),
          softwareApplicationLd({
            name: seo.toolImpliedTitle,
            description: seo.toolImpliedAppDesc,
            path: "/tools/implied-probability",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolImpliedTitle}
        description={seo.toolImpliedDesc}
        calculator={<ImpliedProbabilityClient />}
        howItWorks={
          <>
            <p>{seo.toolImpliedHow}</p>
          </>
        }
        faq={
          <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
            <h2 className="mb-3 text-base font-semibold text-ink-100">{seo.faqHeader}</h2>
            <div className="space-y-3 text-sm text-ink-300">
              {FAQ.map((it, i) => (
                <div key={i}>
                  <h3 className="font-medium text-ink-200">{it.q}</h3>
                  <p>{it.a}</p>
                </div>
              ))}
            </div>
          </section>
        }
        locale={locale}
      />
    </>
  );
}
