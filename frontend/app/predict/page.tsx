import { ApiError, getCompetitions, getTeams } from "@/lib/api";
import type { Team } from "@/lib/types";
import { PredictForm } from "@/components/PredictForm";
import { PredictView } from "@/components/PredictView";
import { EmptyState } from "@/components/EmptyState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { DisclaimerGuard } from "@/components/DisclaimerGuard";
import { cookies } from "next/headers";
import { en } from "@/lib/i18n/en";
import { zh } from "@/lib/i18n/zh";
import { Suspense } from "react";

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
    backendDown: dict.predict.backendDown,
    backendDownDesc: (m: string) =>
      dict.predict.backendDownDesc.replace("{message}", m),
  };
}

export default async function PredictPage() {
  // Pull competition list + a sample of teams per competition so the
  // <datalist> in the form can suggest names.
  const competitionsResult = await getCompetitions().catch((e) => {
    if (e instanceof ApiError) return e;
    throw e;
  });

  if (competitionsResult instanceof ApiError) {
    const text = localeText();
    return (
      <div className="space-y-4">
        <EmptyState
          title={text.backendDown}
          description={
            <p>
              {text.backendDownDesc(competitionsResult.message)}
            </p>
          }
        />
        <RiskDisclaimer />
      </div>
    );
  }

  const competitions = competitionsResult;

  // Fetch team lists for the top competitions (by match_count) plus the "World Cup" if it exists.
  // This keeps the page response time reasonable even when the database has thousands of teams.
  const sortedComps = [...competitions].sort((a, b) => b.match_count - a.match_count);
  const top = sortedComps.slice(0, 6);
  if (competitions.some((c) => c.competition === "World Cup") && !top.some((c) => c.competition === "World Cup")) {
    const wc = competitions.find((c) => c.competition === "World Cup");
    if (wc) {
      top.push(wc);
    }
  }
  const teamsByCompetition: Record<string, Team[]> = {};
  await Promise.all(
    top.map(async (c) => {
      const teams = await getTeams({
        competition: c.competition,
        season: c.competition === "World Cup" ? "2026" : undefined,
        limit: c.competition === "World Cup" ? 100 : 80,
      }).catch(
        () => [] as Team[],
      );
      teamsByCompetition[c.competition] = teams;
    }),
  );

  return (
    <DisclaimerGuard>
      <PredictView>
        <Suspense fallback={<div className="text-sm text-ink-400">加载预测表单中...</div>}>
          <PredictForm
            competitions={competitions}
            teamsByCompetition={teamsByCompetition}
          />
        </Suspense>
      </PredictView>
    </DisclaimerGuard>
  );
}
