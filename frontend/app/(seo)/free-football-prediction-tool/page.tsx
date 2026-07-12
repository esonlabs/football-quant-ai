import { cookies } from "next/headers";
import { JsonLd } from "@/components/seo/JsonLd";
import { ToolLayout } from "@/components/seo/ToolLayout";
import { buildSeoMetadata } from "@/lib/seo/metadata";
import { breadcrumbLd, softwareApplicationLd, faqLd } from "@/lib/seo/jsonld";
import { PredictV2Form } from "@/components/PredictV2Form";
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
  title: "Free Football Prediction Tool",
  description:
    "Run a real-data football prediction using persisted Elo ratings, calibrated ensemble probabilities and optional market odds.",
  path: "/free-football-prediction-tool",
  keywords: [
    "free football prediction",
    "football probability model",
    "Elo football prediction",
  ],
});

export default function FreeDemoPage() {
  const locale = detectLocale();
  const seo = DICTS[locale].seo;
  const FAQ: { q: string; a: string }[] = [
    { q: seo.freeDemoFaq1Q, a: seo.freeDemoFaq1A },
    { q: seo.freeDemoFaq2Q, a: seo.freeDemoFaq2A },
  ];

  return (
    <>
      <JsonLd
        data={[
          breadcrumbLd([
            { name: seo.home, url: "/" },
            {
              name: seo.freeDemoTitle,
              url: "/free-football-prediction-tool",
            },
          ]),
          softwareApplicationLd({
            name: seo.freeDemoTitle,
            description: seo.freeDemoAppDesc,
            path: "/free-football-prediction-tool",
          }),
          faqLd(FAQ),
        ]}
      />
      <ToolLayout
        title={seo.freeDemoTitle}
        description={seo.freeDemoDesc}
        calculator={<PredictV2Form />}
        howItWorks={
          <>
            <p>{seo.freeDemoHow1}</p>
            <p>{seo.freeDemoHow2}</p>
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
