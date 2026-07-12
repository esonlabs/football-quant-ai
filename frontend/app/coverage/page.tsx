import { ApiError, getCoverage } from "@/lib/api";
import { CoverageView } from "@/components/CoverageView";
import { EmptyState } from "@/components/EmptyState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { cookies } from "next/headers";
import { en } from "@/lib/i18n/en";
import { zh } from "@/lib/i18n/zh";

export const dynamic = "force-dynamic";

function getDict() {
  let locale: "en" | "zh" = "en";
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh") locale = "zh";
  } catch {
    // ignore
  }
  return locale === "zh" ? zh : en;
}

export default async function CoveragePage() {
  const dict = getDict();
  const result = await getCoverage().catch((e) => e);
  if (result instanceof Error) {
    return (
      <div className="space-y-4">
        <EmptyState
          title={dict.coverage.backendError}
          description={
            <p>
              {dict.coverage.backendErrorDesc.replace("{message}", result.message)}
            </p>
          }
        />
        <RiskDisclaimer />
      </div>
    );
  }

  return (
    <CoverageView
      summary={result.summary}
      reportMarkdown={result.report_markdown}
    />
  );
}
