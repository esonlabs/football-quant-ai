"use client";

import { useEffect, useState, use } from "react";

interface WCResult {
  match_date: string;
  home_team: string;
  away_team: string;
  home_elo: number;
  away_elo: number;
  temperature: number;
  state_version: string;
  home_win_probability: number;
  draw_probability: number;
  away_win_probability: number;
  home_odds?: number | null;
  draw_odds?: number | null;
  away_odds?: number | null;
  home_edge?: number | null;
  draw_edge?: number | null;
  away_edge?: number | null;
  home_ev?: number | null;
  draw_ev?: number | null;
  away_ev?: number | null;
  value_signal?: string | null;
  actual_result: string | null;
  stage: string;
}

interface Summary {
  total: number;
  succeeded: number;
  failed: number;
  total_ms: number;
  state_version: string | null;
}

const STAGE_ORDER = ["Group 1", "Group 2", "Group 3", "Group 4", "Group A", "Group B", "Group C", "Group D", "Group E", "Group F", "Group G", "Group H", "Round of 16", "Quarter-finals", "Semi-finals", "Third-place", "Final"];

export default function WcYearPage({ params }: { params: Promise<{ year: string }> }) {
  const { year } = use(params);
  const [results, setResults] = useState<WCResult[] | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetch("/api/predict_worldcup/next", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ season: year, max_matches: 200 }),
    })
      .then((r) => r.json())
      .then((d) => {
        setResults(d.results || []);
        setSummary(d.summary || null);
        setLoading(false);
      })
      .catch((e) => {
        setErr(String(e));
        setLoading(false);
      });
  }, [year]);

  if (err) return <div className="p-6 text-red-600">错误: {err}</div>;
  if (loading || !results) return <div className="p-6 text-slate-500">加载中(模型预测每场比赛)...</div>;

  const byStage: Record<string, WCResult[]> = {};
  for (const r of results) {
    const s = r.stage || "Unknown";
    if (!byStage[s]) byStage[s] = [];
    byStage[s].push(r);
  }
  const stages = Object.keys(byStage).sort((a, b) => {
    const ia = STAGE_ORDER.indexOf(a);
    const ib = STAGE_ORDER.indexOf(b);
    if (ia < 0 && ib < 0) return a.localeCompare(b);
    if (ia < 0) return 1;
    if (ib < 0) return -1;
    return ia - ib;
  });

  const correct = results.filter((r) => r.actual_result && (
    (r.home_win_probability > r.draw_probability && r.home_win_probability > r.away_win_probability && r.actual_result === "H") ||
    (r.draw_probability > r.home_win_probability && r.draw_probability > r.away_win_probability && r.actual_result === "D") ||
    (r.away_win_probability > r.home_win_probability && r.away_win_probability > r.draw_probability && r.actual_result === "A")
  )).length;
  const with_result = results.filter((r) => r.actual_result).length;
  const accuracy = with_result > 0 ? (correct / with_result) * 100 : 0;

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <header>
        <h1 className="text-3xl font-bold">世界杯 {year}</h1>
        <p className="text-sm text-slate-500 mt-1">
          {summary && `${summary.succeeded} 场比赛,模型预测耗时 ${summary.total_ms}ms`}
          {with_result > 0 && ` · 命中率 ${accuracy.toFixed(1)}% (${correct}/${with_result})`}
        </p>
        <a href="/wc-archive" className="text-xs text-blue-600 hover:underline">← 返回所有届</a>
      </header>

      {stages.map((stage) => (
        <section key={stage}>
          <h2 className="text-lg font-semibold mb-2">{stage} <span className="text-slate-400 text-sm">({byStage[stage].length})</span></h2>
          <div className="space-y-2">
            {byStage[stage].map((m, i) => (
              <MatchRow key={`${m.match_date}-${m.home_team}-${m.away_team}-${i}`} m={m} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function MatchRow({ m }: { m: WCResult }) {
  const [hp, dp, ap] = [m.home_win_probability, m.draw_probability, m.away_win_probability];
  const top = Math.max(hp, dp, ap);
  const topPick = top === hp ? "H" : top === dp ? "D" : "A";
  const correct = m.actual_result === topPick;
  const correctMark = m.actual_result
    ? (correct ? <span className="text-emerald-600">✓</span> : <span className="text-rose-500">✗</span>)
    : <span className="text-slate-400">—</span>;

  return (
    <div className="rounded border bg-white px-3 py-2 text-sm">
      <div className="flex items-center justify-between">
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400 font-mono">{m.match_date}</span>
            {m.actual_result && <span className="text-xs text-slate-500">({m.actual_result})</span>}
            {correctMark}
          </div>
          <div className="mt-0.5">
            <span className="font-medium">{m.home_team}</span>
            <span className="mx-2 text-slate-400">vs</span>
            <span className="font-medium">{m.away_team}</span>
          </div>
        </div>
        <div className="text-right text-xs font-mono">
          <div>
            <span className="inline-block w-12 text-emerald-600">主 {(hp * 100).toFixed(0)}%</span>
            <span className="inline-block w-12 text-slate-500">平 {(dp * 100).toFixed(0)}%</span>
            <span className="inline-block w-12 text-rose-600">客 {(ap * 100).toFixed(0)}%</span>
          </div>
          <div className="text-slate-400 mt-0.5">
            ELO {m.home_elo.toFixed(0)} / {m.away_elo.toFixed(0)} · T {m.temperature.toFixed(2)}
          </div>
        </div>
      </div>
      {m.value_signal && (
        <div className="mt-1 text-xs text-slate-500">
          信号: <span className="font-mono">{m.value_signal}</span>
          {m.away_ev !== undefined && m.away_ev !== null && m.away_ev > 0 && (
            <span className="ml-2">客 EV: {(m.away_ev * 100).toFixed(1)}%</span>
          )}
        </div>
      )}
    </div>
  );
}
