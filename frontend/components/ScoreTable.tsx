import type { ScoreProbability } from "@/lib/types";
import { Award } from "lucide-react";

function pct(v: number): string {
  if (!Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

/**
 * Top-N most likely scorelines, rendered as a compact table.
 */
export function ScoreTable({
  scores,
  topN = 5,
}: {
  scores: ScoreProbability[];
  topN?: number;
}) {
  const rows = (scores || []).slice(0, topN);
  if (rows.length === 0) {
    return (
      <p className="text-sm text-ink-400">暂无比分概率数据。</p>
    );
  }
  const max = Math.max(...rows.map((r) => r.probability || 0), 0.0001);
  return (
    <div className="overflow-hidden rounded-xl border border-ink-700/60 bg-ink-950/20 backdrop-blur-sm">
      <table className="min-w-full border-collapse">
        <thead>
          <tr className="bg-ink-900/50">
            <th className="table-th w-16 text-center">#</th>
            <th className="table-th">比分 (主 - 客)</th>
            <th className="table-th">概率</th>
            <th className="table-th w-1/2">分布比重</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const p = Math.max(0, Math.min(1, row.probability || 0));
            const isTop = i === 0;
            return (
              <tr
                key={row.score}
                className={[
                  "transition-colors duration-200 border-b border-ink-700/35",
                  isTop
                    ? "bg-indigo-500/10 hover:bg-indigo-500/15"
                    : "hover:bg-ink-800/40",
                ].join(" ")}
              >
                <td className="table-td text-center font-mono">
                  {isTop ? (
                    <span className="inline-flex items-center justify-center h-5 w-5 rounded bg-gradient-to-r from-accent-home to-indigo-600 text-[10px] font-black text-white shadow-[0_0_8px_rgba(79,70,229,0.5)]">
                      1
                    </span>
                  ) : (
                    <span className="stat-num text-ink-500 font-bold">{i + 1}</span>
                  )}
                </td>
                <td className="table-td font-mono font-bold tracking-wide">
                  <div className="flex items-center gap-2">
                    <span className={isTop ? "text-accent-homeGlow font-black text-base" : "text-ink-200"}>
                      {row.score}
                    </span>
                    {isTop && (
                      <span className="inline-flex items-center gap-0.5 rounded bg-indigo-500/25 px-1.5 py-0.5 text-[9px] font-black tracking-wider uppercase text-accent-homeGlow border border-indigo-500/30">
                        <Award className="h-2.5 w-2.5" /> 首选
                      </span>
                    )}
                  </div>
                </td>
                <td className={`table-td stat-num font-extrabold ${isTop ? "text-accent-homeGlow text-base" : "text-ink-300"}`}>
                  {pct(p)}
                </td>
                <td className="table-td">
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-ink-950 border border-ink-700/30">
                    <div
                      className={[
                        "h-full rounded-full transition-all duration-500",
                        isTop
                          ? "bg-gradient-to-r from-indigo-600 to-accent-homeGlow shadow-[0_0_8px_rgba(99,102,241,0.5)]"
                          : "bg-gradient-to-r from-indigo-700/70 to-indigo-600/60",
                      ].join(" ")}
                      style={{ width: `${(p / max) * 100}%` }}
                    />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
