import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import PoissonClient from "./PoissonClient";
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
  title: "Poisson Score Probability Calculator",
  description:
    "Compute a 0-0 to 6-6 score probability matrix and 1X2 probabilities from two expected goals values using the Poisson model.",
  path: "/tools/poisson-score-calculator",
  keywords: ["Poisson calculator", "score probability", "expected goals"],
});

export default function PoissonPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [
    { q: seo.poissonFaq1Q, a: seo.poissonFaq1A },
    { q: seo.poissonFaq2Q, a: seo.poissonFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: seo.toolPoissonTitle, url: "/tools/poisson-score-calculator" },
          ]),
          softwareApplicationLd({
            name: seo.toolPoissonTitle,
            description: seo.toolPoissonAppDesc,
            path: "/tools/poisson-score-calculator",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolPoissonTitle}
        description={seo.toolPoissonDesc}
        calculator={<PoissonClient />}
        howItWorks={
          <>
            <p>{seo.toolPoissonHow}</p>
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
