import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import EloClient from "./EloClient";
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
  title: "Elo Rating Explainer and Expected Score Calculator",
  description:
    "Estimate the expected score (win probability) from two Elo ratings plus home advantage. Educational tool for football data research.",
  path: "/tools/elo-explainer",
  keywords: ["Elo rating", "expected score", "Elo explainer"],
});

export default function EloPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [
    { q: seo.eloFaq1Q, a: seo.eloFaq1A },
    { q: seo.eloFaq2Q, a: seo.eloFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: seo.toolEloTitle, url: "/tools/elo-explainer" },
          ]),
          softwareApplicationLd({
            name: seo.toolEloTitle,
            description: seo.toolEloAppDesc,
            path: "/tools/elo-explainer",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolEloTitle}
        description={seo.toolEloDesc}
        calculator={<EloClient />}
        howItWorks={
          <>
            <p>{seo.toolEloHow}</p>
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
