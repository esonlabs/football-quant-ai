import * as React from "react";

export interface LeagueStats {
  matches?: number | null;
  teams?: number | null;
  goals?: number | null;
  home_win_pct?: number | null;
  draw_pct?: number | null;
  away_win_pct?: number | null;
  seasons?: string[] | null;
}

export function LeagueStatsCard({ league, locale = "en" }: { league: LeagueStats; locale?: "zh" | "en" }) {
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        {locale === "zh" ? "联赛概览" : "League overview"}
      </h3>
      <div className="grid grid-cols-2 gap-3 text-sm text-ink-200 sm:grid-cols-4">
        <Stat label={locale === "zh" ? "比赛场次" : "Matches"} value={league.matches ?? "—"} />
        <Stat label={locale === "zh" ? "参赛球队" : "Teams"} value={league.teams ?? "—"} />
        <Stat label={locale === "zh" ? "总进球数" : "Goals"} value={league.goals ?? "—"} />
        <Stat label={locale === "zh" ? "历史赛季" : "Seasons"} value={league.seasons?.length ?? "—"} />
      </div>
      {league.home_win_pct != null && (
        <div className="mt-4 grid grid-cols-3 gap-2 text-xs text-ink-400">
          <div>
            <div className="font-medium text-ink-200">{locale === "zh" ? "主胜" : "Home win"}</div>
            <div>{(league.home_win_pct * 100).toFixed(1)}%</div>
          </div>
          <div>
            <div className="font-medium text-ink-200">{locale === "zh" ? "平局" : "Draw"}</div>
            <div>
              {league.draw_pct != null
                ? (league.draw_pct * 100).toFixed(1) + "%"
                : "—"}
            </div>
          </div>
          <div>
            <div className="font-medium text-ink-200">{locale === "zh" ? "客胜" : "Away win"}</div>
            <div>
              {league.away_win_pct != null
                ? (league.away_win_pct * 100).toFixed(1) + "%"
                : "—"}
            </div>
          </div>
        </div>
      )}
      {league.seasons && league.seasons.length > 0 && (
        <div className="mt-3 text-xs text-ink-400">
          <span className="font-medium text-ink-200">{locale === "zh" ? "数据覆盖: " : "Coverage: "}</span>
          {league.seasons.join(", ")}
        </div>
      )}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-ink-400">
        {label}
      </div>
      <div className="text-base text-ink-100">{value}</div>
    </div>
  );
}
