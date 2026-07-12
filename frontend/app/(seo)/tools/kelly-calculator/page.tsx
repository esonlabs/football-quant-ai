import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import KellyClient from "./KellyClient";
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
  title: "Kelly Criterion Calculator (Theoretical Exposure Reference)",
  description:
    "Compute the theoretical Kelly stake size with fractional Kelly and a maximum exposure cap. Educational tool; not betting advice.",
  path: "/tools/kelly-calculator",
  keywords: ["Kelly criterion", "Kelly calculator", "fractional Kelly"],
});

export default function KellyPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ = [
    { q: seo.kellyFaq1Q, a: seo.kellyFaq1A },
    { q: seo.kellyFaq2Q, a: seo.kellyFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            { name: "Tools", url: "/tools" },
            { name: seo.toolKellyTitle, url: "/tools/kelly-calculator" },
          ]),
          softwareApplicationLd({
            name: seo.toolKellyTitle,
            description: seo.toolKellyAppDesc,
            path: "/tools/kelly-calculator",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.toolKellyTitle}
        description={seo.toolKellyDesc}
        calculator={<KellyClient />}
        howItWorks={
          <>
            <p>{seo.toolKellyHow}</p>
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
