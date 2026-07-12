"use client";

import { useEffect, useState } from "react";

interface TeamSummary {
  name: string;
  appearances: number;
  wins: number;
  draws: number;
  losses: number;
  goals_for: number;
  goals_against: number;
  best_result: string;
  champion_years?: number[];
}

const SEASONS = [1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974, 1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022, 2026];

export default function WcArchivePage() {
  const [teams, setTeams] = useState<TeamSummary[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    fetch("/api/worldcup/teams")
      .then((r) => r.json())
      .then((d) => setTeams(d))
      .catch((e) => setErr(String(e)));
  }, []);
  if (err) return <div className="p-6 text-red-600">错误: {err}</div>;
  if (!teams) return <div className="p-6 text-slate-500">加载中...</div>;
  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <header>
        <h1 className="text-3xl font-bold">历届世界杯(交互式)</h1>
        <p className="text-sm text-slate-500 mt-1">
          基于 SQLite matches 表,共 {SEASONS.length} 届,1,068 场比赛。
          静态 SEO 内容请见 <a href="/world-cup" className="text-blue-600 hover:underline">/world-cup</a>。
        </p>
      </header>

      <section>
        <h2 className="text-xl font-semibold mb-3">按届浏览(点击进入单届预测)</h2>
        <div className="grid grid-cols-3 sm:grid-cols-5 md:grid-cols-7 gap-2">
          {SEASONS.map((y) => (
            <a
              key={y}
              href={`/wc-archive/${y}`}
              className="rounded border bg-white px-3 py-2 text-center text-sm hover:bg-blue-50 hover:border-blue-300"
            >
              {y}
            </a>
          ))}
        </div>
      </section>

      <section>
        <h2 className="text-xl font-semibold mb-3">球队汇总(按最好成绩 + 出场届数)</h2>
        <div className="overflow-x-auto rounded border bg-white">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="text-left px-3 py-2">球队</th>
                <th className="text-right px-3 py-2">出场</th>
                <th className="text-right px-3 py-2">W</th>
                <th className="text-right px-3 py-2">D</th>
                <th className="text-right px-3 py-2">L</th>
                <th className="text-right px-3 py-2">进球</th>
                <th className="text-right px-3 py-2">失球</th>
                <th className="text-left px-3 py-2">最好成绩</th>
                <th className="text-left px-3 py-2">夺冠年份</th>
              </tr>
            </thead>
            <tbody>
              {teams.slice(0, 50).map((t) => (
                <tr key={t.name} className="border-t hover:bg-slate-50">
                  <td className="px-3 py-2 font-medium">{t.name}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.appearances}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.wins}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.draws}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.losses}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.goals_for}</td>
                  <td className="text-right px-3 py-2 font-mono">{t.goals_against}</td>
                  <td className="px-3 py-2">
                    <span className={
                      t.best_result === "Winner"
                        ? "text-amber-600 font-semibold"
                        : "text-slate-600"
                    }>
                      {t.best_result}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-xs text-slate-500">
                    {t.champion_years && t.champion_years.length > 0
                      ? t.champion_years.join(", ")
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {teams.length > 50 && (
          <p className="text-xs text-slate-500 mt-2">显示前 50 / 共 {teams.length} 队</p>
        )}
      </section>
    </div>
  );
}
