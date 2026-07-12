import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import EVClient from "./EVClient";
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
  title: "Expected Value (EV) Calculator for Football Probability",
  description:
    "Compute the theoretical expected value of a football probability vs a decimal odds price. Educational tool for football data research; not betting advice.",
  path: "/tools/ev-calculator",
  keywords: ["EV calculator", "expected value football", "probability vs odds"],
});

export default function EVPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [{ q: seo.evFaq1Q, a: seo.evFaq1A }];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: seo.toolEVTitle, url: "/tools/ev-calculator" },
          ]),
          softwareApplicationLd({
            name: seo.toolEVTitle,
            description: seo.toolEVAppDesc,
            path: "/tools/ev-calculator",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolEVTitle}
        description={seo.toolEVDesc}
        calculator={<EVClient />}
        howItWorks={
          <>
            <p>{seo.toolEVHow}</p>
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
