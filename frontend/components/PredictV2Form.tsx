"use client";

import { useState } from "react";
import { predictV2 } from "@/lib/api";
import type { PredictV2Response } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";
import { translateName, normalizeToEn } from "@/lib/i18n/names";

/**
 * 极简 V2 预测表单(Phase 10):
 * - 输入:主队 / 客队 / 联赛 / (可选) 赔率
 * - 调用 POST /api/predict_v2
 * - 展示:3 个概率条 + ELO + temperature + state_version + (有赔率时) edge/ev/signal
 *
 * 这是个独立的公开预测端点，直接使用持久化真实模型状态。
 * v1 (/api/predict) 仍走 AuthGuard + disclaimer 流程。
 */
export function PredictV2Form() {
  const { t, locale } = useLanguage();
  const [homeTeam, setHomeTeam] = useState(() => translateName("Argentina", locale));
  const [awayTeam, setAwayTeam] = useState(() => translateName("France", locale));
  const [competition, setCompetition] = useState(() => translateName("World Cup", locale));
  const [homeOdds, setHomeOdds] = useState("2.10");
  const [drawOdds, setDrawOdds] = useState("3.20");
  const [awayOdds, setAwayOdds] = useState("3.50");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PredictV2Response | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const out = await predictV2({
        home_team: normalizeToEn(homeTeam).trim(),
        away_team: normalizeToEn(awayTeam).trim(),
        competition: normalizeToEn(competition).trim(),
        home_odds: homeOdds ? Number(homeOdds) : null,
        draw_odds: drawOdds ? Number(drawOdds) : null,
        away_odds: awayOdds ? Number(awayOdds) : null,
      });
      setResult(out);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <form
        onSubmit={submit}
        className="grid grid-cols-1 md:grid-cols-3 gap-3 rounded-lg border p-4"
      >
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.homeTeam")}</span>
          <input
            value={homeTeam}
            onChange={(e) => setHomeTeam(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            required
          />
        </label>
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.awayTeam")}</span>
          <input
            value={awayTeam}
            onChange={(e) => setAwayTeam(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            required
          />
        </label>
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.competition")}</span>
          <input
            value={competition}
            onChange={(e) => setCompetition(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            required
          />
        </label>
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.homeOddsOptional")}</span>
          <input
            value={homeOdds}
            onChange={(e) => setHomeOdds(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            placeholder="1.67"
          />
        </label>
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.drawOddsOptional")}</span>
          <input
            value={drawOdds}
            onChange={(e) => setDrawOdds(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            placeholder="4.0"
          />
        </label>
        <label className="text-sm">
          <span className="block text-xs font-medium text-slate-500 mb-1">{t("predictV2.awayOddsOptional")}</span>
          <input
            value={awayOdds}
            onChange={(e) => setAwayOdds(e.target.value)}
            className="w-full rounded border px-2 py-1.5 text-sm"
            placeholder="5.0"
          />
        </label>
        <div className="md:col-span-3 flex items-center gap-3">
          <button
            type="submit"
            disabled={loading}
            className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? t("predictV2.submitting") : t("predictV2.submit")}
          </button>
          <span className="text-xs text-slate-500">
            {t("predictV2.apiCallHint")} <code className="bg-slate-100 px-1 rounded">POST /api/predict_v2</code>
          </span>
        </div>
      </form>

      {error && (
        <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-700">
          {t("predictV2.errorTitle")}: {error}
        </div>
      )}

      {result && !result.error && (
        <div className="rounded-lg border p-4 space-y-3">
          {result.input_corrections && result.input_corrections.length > 0 && (
            <div className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              <div className="font-semibold mb-1">{locale === "zh" ? "已按真实数据自动纠正输入" : "Inputs matched to real data"}</div>
              <ul className="list-disc pl-4 space-y-0.5">
                {result.input_corrections.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </div>
          )}
          <div className="flex items-baseline justify-between">
            <h3 className="text-lg font-semibold">
              {translateName(result.home_team, locale)} <span className="text-slate-400">vs</span> {translateName(result.away_team, locale)}
            </h3>
            <span className="text-xs text-slate-500">
              {translateName(result.competition, locale)} · {result.match_date} · {t("predictV2.stateLabel", { state: result.state_version })}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <ProbBar label={t("predictV2.homeWin")} value={result.home_win_probability} color="bg-emerald-500" />
            <ProbBar label={t("predictV2.draw")} value={result.draw_probability} color="bg-slate-500" />
            <ProbBar label={t("predictV2.awayWin")} value={result.away_win_probability} color="bg-rose-500" />
          </div>

          <div className="grid grid-cols-2 gap-2 text-sm">
            <KV k={t("predictV2.homeElo")} v={result.home_elo.toFixed(1)} />
            <KV k={t("predictV2.awayElo")} v={result.away_elo.toFixed(1)} />
            <KV k={t("predictV2.temperature")} v={result.temperature.toFixed(4)} />
            <KV k={t("predictV2.model")} v={result.model} />
          </div>

          {result.value_signal && (
            <div className="border-t pt-3 mt-3">
              <h4 className="text-sm font-semibold mb-2">{t("predictV2.valueAnalysisTitle")}</h4>
              <div className="grid grid-cols-3 gap-2 text-sm">
                <EdgeBox side={t("predictV2.homeWin")} edge={result.home_edge} ev={result.home_ev} signal={result.value_signal} />
                <EdgeBox side={t("predictV2.draw")} edge={result.draw_edge} ev={result.draw_ev} signal={result.value_signal} />
                <EdgeBox side={t("predictV2.awayWin")} edge={result.away_edge} ev={result.away_ev} signal={result.value_signal} />
              </div>
            </div>
          )}
        </div>
      )}

      {result?.error && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-700">
          {t("predictV2.modelErrorTitle")}: {result.error}
        </div>
      )}
    </div>
  );
}

function ProbBar({ label, value, color }: { label: string; value: number; color: string }) {
  const pct = Math.round(value * 100);
  return (
    <div>
      <div className="flex justify-between text-xs text-slate-600 mb-1">
        <span>{label}</span>
        <span className="font-mono">{pct}%</span>
      </div>
      <div className="h-2 w-full rounded bg-slate-100">
        <div
          className={`h-2 rounded ${color} transition-all`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function KV({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between">
      <span className="text-slate-500">{k}</span>
      <span className="font-mono">{v}</span>
    </div>
  );
}

function EdgeBox({ side, edge, ev, signal }: { side: string; edge?: number | null; ev?: number | null; signal: string }) {
  const { t } = useLanguage();
  if (edge === undefined || edge === null) {
    return <div className="rounded border p-2 text-xs text-slate-400">{t("predictV2.noOdds")}</div>;
  }
  const edgePct = (edge * 100).toFixed(1);
  const evPct = ev !== undefined && ev !== null ? (ev * 100).toFixed(1) : "—";
  const positive = (edge ?? 0) > 0;
  return (
    <div className={`rounded border p-2 text-xs ${positive ? "border-emerald-300 bg-emerald-50" : "border-slate-200"}`}>
      <div className="font-medium">{side}</div>
      <div className="flex justify-between mt-1">
        <span className="text-slate-500">{t("predictV2.edgeLabel")}</span>
        <span className={`font-mono ${positive ? "text-emerald-700" : "text-slate-600"}`}>
          {positive ? "+" : ""}{edgePct}%
        </span>
      </div>
      <div className="flex justify-between">
        <span className="text-slate-500">{t("predictV2.evLabel")}</span>
        <span className={`font-mono ${(ev ?? 0) > 0 ? "text-emerald-700" : "text-slate-600"}`}>
          {evPct}%
        </span>
      </div>
    </div>
  );
}
