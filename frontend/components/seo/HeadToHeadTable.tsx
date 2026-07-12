import * as React from "react";

export interface H2HMatch {
  date: string;
  competition?: string | null;
  home: string;
  away: string;
  home_goals: number | null;
  away_goals: number | null;
}

export function HeadToHeadTable({
  home,
  away,
  matches,
  locale = "en",
}: {
  home: string;
  away: string;
  matches: H2HMatch[];
  locale?: "zh" | "en";
}) {
  if (!matches.length) {
    return (
      <section className="rounded-xl border border-ink-700 bg-ink-900 p-5 text-sm text-ink-300">
        {locale === "zh"
          ? "数据库中暂无可用的两队历史交锋数据。"
          : "No sufficient head-to-head data is available for these teams in the current database."}
      </section>
    );
  }
  let hWin = 0,
    dWin = 0,
    aWin = 0;
  for (const m of matches) {
    if (m.home_goals == null || m.away_goals == null) continue;
    if (m.home_goals > m.away_goals) hWin++;
    else if (m.home_goals === m.away_goals) dWin++;
    else aWin++;
  }
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        {locale === "zh" ? "历史交锋汇总" : "Head-to-head summary"}
      </h3>
      <div className="mb-4 grid grid-cols-3 gap-2 text-center text-sm text-ink-200">
        <div>
          <div className="text-[11px] uppercase text-ink-400">{home} {locale === "zh" ? "胜" : "wins"}</div>
          <div className="text-lg font-semibold">{hWin}</div>
        </div>
        <div>
          <div className="text-[11px] uppercase text-ink-400">{locale === "zh" ? "平局" : "Draws"}</div>
          <div className="text-lg font-semibold">{dWin}</div>
        </div>
        <div>
          <div className="text-[11px] uppercase text-ink-400">{away} {locale === "zh" ? "胜" : "wins"}</div>
          <div className="text-lg font-semibold">{aWin}</div>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm text-ink-200">
          <thead>
            <tr className="border-b border-ink-700 text-left text-[11px] uppercase tracking-wider text-ink-400">
              <th className="py-2 pr-3">{locale === "zh" ? "日期" : "Date"}</th>
              <th className="py-2 pr-3">{locale === "zh" ? "赛事" : "Competition"}</th>
              <th className="py-2 pr-3">{locale === "zh" ? "对阵" : "Match"}</th>
              <th className="py-2 pr-3">{locale === "zh" ? "比分" : "Score"}</th>
            </tr>
          </thead>
          <tbody>
            {matches.slice(0, 20).map((m, idx) => (
              <tr key={idx} className="border-b border-ink-800">
                <td className="py-2 pr-3 text-xs text-ink-400">
                  {(m.date || "").slice(0, 10)}
                </td>
                <td className="py-2 pr-3 text-xs text-ink-400">
                  {m.competition || "—"}
                </td>
                <td className="py-2 pr-3">
                  {m.home} vs {m.away}
                </td>
                <td className="py-2 pr-3 font-mono">
                  {m.home_goals != null && m.away_goals != null
                    ? `${m.home_goals} - ${m.away_goals}`
                    : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
