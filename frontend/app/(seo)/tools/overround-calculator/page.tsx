import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import OverroundClient from "./OverroundClient";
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
  title: "Overround Calculator for Football Markets",
  description:
    "Compute the bookmaker market margin (overround) from three-way decimal odds. Free, browser-based, for football data research only.",
  path: "/tools/overround-calculator",
  keywords: ["overround calculator", "market margin", "bookmaker margin"],
});

export default function OverroundPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [
    { q: seo.overroundFaq1Q, a: seo.overroundFaq1A },
    { q: seo.overroundFaq2Q, a: seo.overroundFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: seo.toolOverroundTitle, url: "/tools/overround-calculator" },
          ]),
          softwareApplicationLd({
            name: seo.toolOverroundTitle,
            description: seo.toolOverroundAppDesc,
            path: "/tools/overround-calculator",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolOverroundTitle}
        description={seo.toolOverroundDesc}
        calculator={<OverroundClient />}
        howItWorks={
          <>
            <p>{seo.toolOverroundHow}</p>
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
