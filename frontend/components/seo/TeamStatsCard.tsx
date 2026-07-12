import * as React from "react";

export interface TeamStats {
  matches?: number | null;
  wins?: number | null;
  draws?: number | null;
  losses?: number | null;
  goals_for?: number | null;
  goals_against?: number | null;
  home_wins?: number | null;
  home_goals_for?: number | null;
  home_goals_against?: number | null;
  away_wins?: number | null;
  away_goals_for?: number | null;
  away_goals_against?: number | null;
  elo?: number | null;
  form_last5?: string | null;
  form_last10?: string | null;
}

function pct(num?: number | null, den?: number | null): string {
  if (num == null || den == null || !den) return "—";
  return ((num / den) * 100).toFixed(1) + "%";
}

function avg(num?: number | null, den?: number | null): string {
  if (num == null || den == null || !den) return "—";
  return (num / den).toFixed(2);
}

export function TeamStatsCard({ team, locale = "en" }: { team: TeamStats; locale?: "zh" | "en" }) {
  const m = team.matches || 0;
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        {locale === "zh" ? "球队数据统计" : "Team statistics"}
      </h3>
      <div className="grid grid-cols-2 gap-3 text-sm text-ink-200 sm:grid-cols-3">
        <Stat label={locale === "zh" ? "比赛场次" : "Matches"} value={team.matches ?? "—"} />
        <Stat label={locale === "zh" ? "胜率" : "Win rate"} value={pct(team.wins, m)} />
        <Stat label={locale === "zh" ? "平局率" : "Draw rate"} value={pct(team.draws, m)} />
        <Stat label={locale === "zh" ? "负率" : "Loss rate"} value={pct(team.losses, m)} />
        <Stat label={locale === "zh" ? "场均进球" : "Goals/match"} value={avg(team.goals_for, m)} />
        <Stat
          label={locale === "zh" ? "场均失球" : "Conceded/match"}
          value={avg(team.goals_against, m)}
        />
        {team.elo != null && <Stat label="Elo" value={team.elo.toFixed(0)} />}
      </div>
      {(team.form_last5 || team.form_last10) && (
        <div className="mt-4 grid gap-2 text-sm">
          {team.form_last10 && (
            <FormBar label={locale === "zh" ? "近 10 场" : "Last 10"} form={team.form_last10} />
          )}
          {team.form_last5 && (
            <FormBar label={locale === "zh" ? "近 5 场" : "Last 5"} form={team.form_last5} />
          )}
        </div>
      )}
      {(team.home_wins != null || team.away_wins != null) && (
        <div className="mt-4 grid grid-cols-2 gap-3 text-xs text-ink-400">
          <div>
            <div className="font-medium text-ink-200">{locale === "zh" ? "主场" : "Home"}</div>
            <div>{locale === "zh" ? "胜场: " : "Wins: "}{team.home_wins ?? "—"}</div>
            <div>
              {locale === "zh" ? "进球/失球: " : "Goals: "}{team.home_goals_for ?? "—"} / {team.home_goals_against ?? "—"}
            </div>
          </div>
          <div>
            <div className="font-medium text-ink-200">{locale === "zh" ? "客场" : "Away"}</div>
            <div>{locale === "zh" ? "胜场: " : "Wins: "}{team.away_wins ?? "—"}</div>
            <div>
              {locale === "zh" ? "进球/失球: " : "Goals: "}{team.away_goals_for ?? "—"} / {team.away_goals_against ?? "—"}
            </div>
          </div>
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

function FormBar({ label, form }: { label: string; form: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-16 text-[11px] uppercase text-ink-400">{label}</span>
      <div className="flex flex-wrap gap-1">
        {form
          .toUpperCase()
          .split("")
          .map((c, i) => (
            <span
              key={i}
              className={
                "flex h-5 w-5 items-center justify-center rounded text-[10px] font-bold " +
                (c === "W"
                  ? "bg-emerald-500/20 text-emerald-300"
                  : c === "D"
                    ? "bg-amber-500/20 text-amber-300"
                    : c === "L"
                      ? "bg-rose-500/20 text-rose-300"
                      : "bg-ink-700 text-ink-300")
              }
            >
              {c}
            </span>
          ))}
      </div>
    </div>
  );
}
