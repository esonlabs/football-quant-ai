import type { MatchItem } from "@/lib/types";
import { ChevronLeft, ChevronRight, Calendar, Info } from "lucide-react";
import { useLanguage } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";
import Link from "next/link";

const RESULT_LABEL: Record<string, string> = {
  H: "主胜",
  D: "平局",
  A: "客胜",
};

const QUALITY_TONE: Record<string, string> = {
  complete: "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20",
  partial: "bg-amber-500/10 text-amber-400 border border-amber-500/20",
  scheduled_no_result: "bg-indigo-500/10 text-accent-homeGlow border border-indigo-500/20",
  failed: "bg-rose-500/10 text-rose-400 border border-rose-500/20",
};

function fmtScore(item: MatchItem): string {
  if (item.home_score == null || item.away_score == null) {
    return "—";
  }
  return `${item.home_score} : ${item.away_score}`;
}

function fmtResult(item: MatchItem): string {
  if (item.home_score == null || item.away_score == null) {
    return "未赛";
  }
  if (item.full_time_result) {
    return RESULT_LABEL[item.full_time_result] || item.full_time_result;
  }
  if (item.home_score > item.away_score) return "主胜";
  if (item.home_score < item.away_score) return "客胜";
  return "平局";
}

function fmtDate(s: string | null | undefined): string {
  if (!s) return "—";
  return s;
}

export function MatchTable({
  items,
  total,
  limit,
  offset,
  onPage,
}: {
  items: MatchItem[];
  total: number;
  limit: number;
  offset: number;
  onPage: (newOffset: number) => void;
}) {
  const { locale } = useLanguage();
  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-ink-700 bg-ink-850/40 p-8 text-center text-sm text-ink-400 backdrop-blur-sm flex flex-col items-center justify-center gap-2">
        <Info className="h-6 w-6 text-ink-500" />
        <p>暂无比赛数据，请调整筛选条件后重试。</p>
      </div>
    );
  }
  const hasPrev = offset > 0;
  const hasNext = offset + limit < total;
  const start = offset + 1;
  const end = Math.min(offset + items.length, total);
  return (
    <div className="card overflow-hidden border-ink-700/60 shadow-glass">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm border-collapse">
          <thead>
            <tr>
              <th className="table-th w-28">日期</th>
              <th className="table-th">赛事</th>
              <th className="table-th w-20">赛季</th>
              <th className="table-th text-right">主队</th>
              <th className="table-th text-center w-24">比分</th>
              <th className="table-th">客队</th>
              <th className="table-th w-24">赛果</th>
              <th className="table-th w-28">数据源</th>
              <th className="table-th w-36">数据质量</th>
              <th className="table-th w-36 text-center">操作</th>
            </tr>
          </thead>
          <tbody>
            {items.map((m) => {
              const hasScore = m.home_score != null && m.away_score != null;
              return (
                <tr
                  key={`${m.id ?? "?"}-${m.match_date ?? ""}-${m.home_team ?? ""}`}
                  className="border-b border-ink-700/30 hover:bg-ink-800/40 transition-colors duration-150"
                >
                  <td className="table-td stat-num text-ink-400 font-medium">
                    <div className="flex items-center gap-1.5">
                      <Calendar className="h-3 w-3 shrink-0 text-ink-500" />
                      {fmtDate(m.match_date)}
                    </div>
                  </td>
                  <td className="table-td font-semibold text-ink-200">{translateName(m.competition, locale) ?? "—"}</td>
                  <td className="table-td text-xs font-mono text-ink-400">{m.season ?? "—"}</td>
                  <td className="table-td text-right font-bold text-ink-200">{translateName(m.home_team, locale) ?? "—"}</td>
                  <td className="table-td text-center">
                    <span className={[
                      "inline-block px-2.5 py-0.5 rounded font-mono text-xs font-black tracking-wider",
                      hasScore ? "bg-indigo-950/80 text-accent-homeGlow border border-indigo-700/30" : "bg-ink-950 text-ink-500 border border-ink-700/20"
                    ].join(" ")}>
                      {fmtScore(m)}
                    </span>
                  </td>
                  <td className="table-td font-bold text-ink-200">{translateName(m.away_team, locale) ?? "—"}</td>
                  <td className="table-td font-medium">
                    <span className={
                      m.full_time_result === "H" ? "text-accent-homeGlow font-semibold" :
                      m.full_time_result === "A" ? "text-accent-awayGlow font-semibold" :
                      m.full_time_result === "D" ? "text-accent-drawGlow font-semibold" : "text-ink-400"
                    }>
                      {fmtResult(m)}
                    </span>
                  </td>
                  <td className="table-td text-xs text-ink-400 font-mono">
                    {m.source ?? "—"}
                  </td>
                  <td className="table-td">
                    {m.data_quality ? (
                      <span
                        className={`badge border ${
                          QUALITY_TONE[m.data_quality] ||
                          "bg-ink-700/50 text-ink-300 border-ink-600/30"
                        }`}
                      >
                        {m.data_quality}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="table-td text-center">
                    <div className="flex items-center justify-center gap-2">
                      <Link
                        href={`/predict?competition=${encodeURIComponent(m.competition ?? "")}&home_team=${encodeURIComponent(m.home_team ?? "")}&away_team=${encodeURIComponent(m.away_team ?? "")}${m.match_date ? `&match_date=${encodeURIComponent(m.match_date)}` : ""}`}
                        className="text-xs font-semibold text-accent-homeGlow hover:underline"
                      >
                        运行预测
                      </Link>
                      {!hasScore && (
                        <>
                          <span className="text-ink-600">|</span>
                          <Link
                            href={`/odds?competition=${encodeURIComponent(m.competition ?? "")}&home_team=${encodeURIComponent(m.home_team ?? "")}&away_team=${encodeURIComponent(m.away_team ?? "")}${m.match_date ? `&match_date=${encodeURIComponent(m.match_date)}` : ""}`}
                            className="text-xs font-semibold text-accent-awayGlow hover:underline"
                          >
                            价值分析
                          </Link>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-ink-700/60 bg-ink-900/40 px-4 py-3.5 text-xs text-ink-400">
        <div className="font-medium">
          显示第 <span className="stat-num text-ink-200 font-bold">{start}</span>–
          <span className="stat-num text-ink-200 font-bold">{end}</span> 条，共
          <span className="stat-num text-accent-homeGlow font-bold">{total}</span> 条
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1 hover:border-indigo-500/30"
            disabled={!hasPrev}
            onClick={() => onPage(Math.max(0, offset - limit))}
          >
            <ChevronLeft className="h-3.5 w-3.5" /> 上一页
          </button>
          <button
            type="button"
            className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1 hover:border-indigo-500/30"
            disabled={!hasNext}
            onClick={() => onPage(offset + limit)}
          >
            下一页 <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
