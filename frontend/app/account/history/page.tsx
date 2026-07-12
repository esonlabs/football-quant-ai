"use client";

import { useEffect, useState } from "react";
import { AuthGuard } from "@/components/AuthGuard";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { ApiError, getUserBacktests, getUserOddsAnalyses, getUserPredictions } from "@/lib/api";
import type {
  BacktestHistoryItem,
  OddsAnalysisHistoryItem,
  PredictionHistoryItem,
} from "@/lib/types";
import { EmptyState } from "@/components/EmptyState";
import { Loader2 } from "lucide-react";

type Tab = "predictions" | "odds" | "backtests";

function fmtPct(v: number | null | undefined) {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

export default function HistoryPage() {
  return (
    <AuthGuard>
      <HistoryBody />
    </AuthGuard>
  );
}

function HistoryBody() {
  const [tab, setTab] = useState<Tab>("predictions");
  return (
    <div className="space-y-5 animate-fade-in-up">
      <header>
        <h1 className="text-2xl font-semibold text-ink-100">我的历史</h1>
        <p className="mt-1 text-sm text-ink-400">查看你过往的预测、赔率分析与回测记录。</p>
      </header>
      <div className="flex flex-wrap gap-2">
        {([
          { k: "predictions" as const, label: "预测" },
          { k: "odds" as const, label: "赔率分析" },
          { k: "backtests" as const, label: "回测" },
        ] as { k: Tab; label: string }[]).map((t) => (
          <button
            key={t.k}
            onClick={() => setTab(t.k)}
            className={[
              "rounded-lg px-3 py-1.5 text-xs font-semibold border transition-all",
              tab === t.k
                ? "bg-indigo-500/10 text-accent-homeGlow border-indigo-500/30"
                : "bg-ink-800/40 text-ink-400 border-ink-700/40 hover:text-ink-200",
            ].join(" ")}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === "predictions" ? <PredictionsTable /> : null}
      {tab === "odds" ? <OddsTable /> : null}
      {tab === "backtests" ? <BacktestsTable /> : null}
      <RiskDisclaimer />
    </div>
  );
}

function PredictionsTable() {
  const [items, setItems] = useState<PredictionHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    (async () => {
      try {
        const r = await getUserPredictions({ limit: 100 });
        setItems(r.items);
        setTotal(r.total);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "无法读取预测历史");
      } finally {
        setLoading(false);
      }
    })();
  }, []);
  if (loading) return <Loader2 className="h-4 w-4 animate-spin text-ink-400" />;
  if (error) return <EmptyState title="读取失败" description={error} />;
  if (items.length === 0)
    return (
      <EmptyState
        title="还没有预测记录"
        description={
          <span>
            前往 <a className="text-accent-homeGlow" href="/predict">预测分析</a> 页面发起你的第一次预测。
          </span>
        }
      />
    );
  return (
    <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
      <table className="w-full text-xs text-ink-300">
        <thead>
          <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
            <th className="px-2 py-1.5 text-left">赛事</th>
            <th className="px-2 py-1.5 text-left">主队 vs 客队</th>
            <th className="px-2 py-1.5 text-left">日期</th>
            <th className="px-2 py-1.5 text-right">主胜</th>
            <th className="px-2 py-1.5 text-right">平</th>
            <th className="px-2 py-1.5 text-right">客胜</th>
            <th className="px-2 py-1.5 text-left">置信度</th>
            <th className="px-2 py-1.5 text-left">时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it) => (
            <tr key={it.history_id} className="border-t border-ink-800/60">
              <td className="px-2 py-1.5 text-ink-100">{it.competition || "—"}</td>
              <td className="px-2 py-1.5">{it.home_team || "—"} vs {it.away_team || "—"}</td>
              <td className="px-2 py-1.5">{it.match_date || "—"}</td>
              <td className="px-2 py-1.5 text-right font-mono">{fmtPct(it.home_win_probability)}</td>
              <td className="px-2 py-1.5 text-right font-mono">{fmtPct(it.draw_probability)}</td>
              <td className="px-2 py-1.5 text-right font-mono">{fmtPct(it.away_win_probability)}</td>
              <td className="px-2 py-1.5">{it.confidence || "—"}</td>
              <td className="px-2 py-1.5 text-ink-500">{it.created_at || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-ink-500">共 {total} 条</p>
    </div>
  );
}

function OddsTable() {
  const [items, setItems] = useState<OddsAnalysisHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    (async () => {
      try {
        const r = await getUserOddsAnalyses({ limit: 100 });
        setItems(r.items);
        setTotal(r.total);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "无法读取赔率分析");
      } finally {
        setLoading(false);
      }
    })();
  }, []);
  if (loading) return <Loader2 className="h-4 w-4 animate-spin text-ink-400" />;
  if (error) return <EmptyState title="读取失败" description={error} />;
  if (items.length === 0)
    return (
      <EmptyState
        title="还没有赔率分析"
        description={
          <span>
            前往 <a className="text-accent-homeGlow" href="/odds">赔率价值分析</a> 开始第一次分析。
          </span>
        }
      />
    );
  return (
    <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
      <table className="w-full text-xs text-ink-300">
        <thead>
          <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
            <th className="px-2 py-1.5 text-left">赛事</th>
            <th className="px-2 py-1.5 text-left">主队 vs 客队</th>
            <th className="px-2 py-1.5 text-right">主赔</th>
            <th className="px-2 py-1.5 text-right">平赔</th>
            <th className="px-2 py-1.5 text-right">客赔</th>
            <th className="px-2 py-1.5 text-left">提供方</th>
            <th className="px-2 py-1.5 text-left">时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it) => (
            <tr key={it.analysis_id} className="border-t border-ink-800/60">
              <td className="px-2 py-1.5 text-ink-100">{it.competition || "—"}</td>
              <td className="px-2 py-1.5">{it.home_team || "—"} vs {it.away_team || "—"}</td>
              <td className="px-2 py-1.5 text-right font-mono">{it.home_odds ?? "—"}</td>
              <td className="px-2 py-1.5 text-right font-mono">{it.draw_odds ?? "—"}</td>
              <td className="px-2 py-1.5 text-right font-mono">{it.away_odds ?? "—"}</td>
              <td className="px-2 py-1.5">{it.odds_provider || "—"}</td>
              <td className="px-2 py-1.5 text-ink-500">{it.created_at || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-ink-500">共 {total} 条</p>
    </div>
  );
}

function BacktestsTable() {
  const [items, setItems] = useState<BacktestHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    (async () => {
      try {
        const r = await getUserBacktests({ limit: 100 });
        setItems(r.items);
        setTotal(r.total);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "无法读取回测历史");
      } finally {
        setLoading(false);
      }
    })();
  }, []);
  if (loading) return <Loader2 className="h-4 w-4 animate-spin text-ink-400" />;
  if (error) return <EmptyState title="读取失败" description={error} />;
  if (items.length === 0)
    return (
      <EmptyState
        title="还没有回测记录"
        description={
          <span>
            前往 <a className="text-accent-homeGlow" href="/backtest">回测分析</a> 页面发起你的第一次回测。
          </span>
        }
      />
    );
  return (
    <div className="card border-ink-700/50 bg-ink-850/40 p-3 overflow-x-auto">
      <table className="w-full text-xs text-ink-300">
        <thead>
          <tr className="text-ink-500 uppercase tracking-wider text-[10px]">
            <th className="px-2 py-1.5 text-left">赛事</th>
            <th className="px-2 py-1.5 text-left">赛季</th>
            <th className="px-2 py-1.5 text-left">模型</th>
            <th className="px-2 py-1.5 text-left">run_id</th>
            <th className="px-2 py-1.5 text-left">时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it) => (
            <tr key={it.backtest_id} className="border-t border-ink-800/60">
              <td className="px-2 py-1.5 text-ink-100">{it.competition || "—"}</td>
              <td className="px-2 py-1.5">{it.season_start} → {it.season_end}</td>
              <td className="px-2 py-1.5">{(it.models || []).join(", ") || "—"}</td>
              <td className="px-2 py-1.5 font-mono text-ink-400">{it.run_id || "—"}</td>
              <td className="px-2 py-1.5 text-ink-500">{it.created_at || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[11px] text-ink-500">共 {total} 条</p>
    </div>
  );
}