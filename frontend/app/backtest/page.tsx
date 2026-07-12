import { ApiError, getCompetitions } from "@/lib/api";
import { BacktestWorkspace } from "@/components/BacktestWorkspace";
import { BacktestView } from "@/components/BacktestView";
import { EmptyState } from "@/components/EmptyState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { ProGuard } from "@/components/ProGuard";
import { DisclaimerGuard } from "@/components/DisclaimerGuard";
import { cookies } from "next/headers";
import { en } from "@/lib/i18n/en";
import { zh } from "@/lib/i18n/zh";

export const dynamic = "force-dynamic";

function localeText(): { backendDown: string; backendDownDesc: (m: string) => string } {
  let locale: "en" | "zh" = "en";
  try {
    const v = cookies().get("fqa.locale")?.value;
    if (v === "zh") locale = "zh";
  } catch {
    // ignore
  }
  const dict = locale === "zh" ? zh : en;
  return {
    backendDown: dict.backtest.backendDown,
    backendDownDesc: (m: string) =>
      dict.backtest.backendDownDesc.replace("{message}", m),
  };
}

export default async function BacktestPage() {
  const result = await getCompetitions().catch((e) => {
    if (e instanceof ApiError) return e;
    throw e;
  });
  if (result instanceof ApiError) {
    const text = localeText();
    return (
      <div className="space-y-4">
        <EmptyState
          title={text.backendDown}
          description={
            <p>
              {text.backendDownDesc(result.message)}
            </p>
          }
        />
        <RiskDisclaimer />
      </div>
    );
  }
  const sorted = [...result].sort((a, b) => b.match_count - a.match_count);
  const hasWorldCup = sorted.some((c) => c.competition === "World Cup");
  const top = hasWorldCup ? "World Cup" : (sorted[0]?.competition ?? "Premier League");
  const defaultSeasonStart = hasWorldCup ? "2018" : "2018-2019";
  const defaultSeasonEnd = hasWorldCup ? "2026" : "2023-2024";
  return (
    <ProGuard>
      <DisclaimerGuard>
        <BacktestView>
          <BacktestWorkspace
            competitions={sorted}
            defaultCompetition={top}
            defaultSeasonStart={defaultSeasonStart}
            defaultSeasonEnd={defaultSeasonEnd}
          />
        </BacktestView>
      </DisclaimerGuard>
    </ProGuard>
  );
}
