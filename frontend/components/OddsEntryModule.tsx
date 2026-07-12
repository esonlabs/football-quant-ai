"use client";

/**
 * 预测页面内的「赔率价值分析入口」(Phase 6)。
 *
 * - 默认折叠
 * - 用户输入三项真实赔率后，调用 /api/odds/analyze
 * - 展示简版 EV / Edge / Kelly / 价值信号
 * - 必须显示免责声明
 */
import { useState } from "react";
import { Calculator, ChevronDown, ChevronRight, Loader2, ShieldAlert } from "lucide-react";
import { ApiError, analyzeOddsValue } from "@/lib/api";
import type { OddsAnalyzeResponse, PredictionResponse } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

interface OddsEntryModuleProps {
  prediction: PredictionResponse;
}

const SIGNAL_LABEL: Record<string, string> = {
  no_signal: "暂无明显价值信号",
  weak_signal: "弱信号",
  moderate_signal: "中等信号",
  strong_signal: "较强信号",
  avoid: "建议回避分析",
};

function fmtPct(v: number | null | undefined, digits: number = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}
function fmtPctSigned(v: number | null | undefined, digits: number = 2): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  const sign = v > 0 ? "+" : "";
  return `${(sign)}${(v * 100).toFixed(digits)}%`;
}

export function OddsEntryModule({ prediction }: OddsEntryModuleProps) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [homeOdds, setHomeOdds] = useState("");
  const [drawOdds, setDrawOdds] = useState("");
  const [awayOdds, setAwayOdds] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<OddsAnalyzeResponse | null>(null);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResult(null);
    const h = parseFloat(homeOdds);
    const d = parseFloat(drawOdds);
    const a = parseFloat(awayOdds);
    if (!Number.isFinite(h) || h <= 1.01) {
      setError("主胜赔率必须 > 1.01（十进制）。");
      return;
    }
    if (!Number.isFinite(d) || d <= 1.01) {
      setError("平局赔率必须 > 1.01（十进制）。");
      return;
    }
    if (!Number.isFinite(a) || a <= 1.01) {
      setError("客胜赔率必须 > 1.01（十进制）。");
      return;
    }
    setSubmitting(true);
    try {
      const resp = await analyzeOddsValue({
        competition: prediction.competition,
        home_team: prediction.home_team,
        away_team: prediction.away_team,
        match_date: prediction.match_date,
        market_odds: { home: h, draw: d, away: a },
        odds_provider: "manual",
      });
      setResult(resp);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "赔率价值分析失败");
    } finally {
      setSubmitting(false);
    }
  };

  const ev = result?.ev;
  const kelly = result?.kelly;
  const signal = result?.value_signal;
  const positive = ev
    ? (["home", "draw", "away"] as const).filter((k) => ev[k]?.is_positive_ev)
    : [];

  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left"
        aria-expanded={open}
      >
        <div className="flex items-center gap-2">
          <Calculator className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <p className="text-sm font-bold text-ink-100">{t("oddsWorkspace.emptyTitle")}</p>
          <span className="rounded-full bg-indigo-500/10 text-indigo-300 border border-indigo-500/30 px-1.5 py-0.5 text-[9.5px] font-bold">
            EV / Kelly
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-ink-400">
          <span>{open ? "收起" : "展开"}</span>
          {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </div>
      </button>
      {open ? (
        <div className="border-t border-ink-700/50 px-4 py-4 space-y-3">
          <p className="text-[11px] text-ink-400 leading-relaxed">
            基于上方模型概率 + 你提供的真实赔率，计算 EV / Edge / 1/4 Kelly 理论资金暴露与价值信号。
            赔率必须来自真实数据源或手动输入。
          </p>
          <form onSubmit={handleAnalyze} className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <Field label="主胜赔率">
              <input
                type="number"
                step={0.01}
                min={1.01}
                value={homeOdds}
                onChange={(e) => setHomeOdds(e.target.value)}
                className="input"
                placeholder="2.10"
              />
            </Field>
            <Field label="平局赔率">
              <input
                type="number"
                step={0.01}
                min={1.01}
                value={drawOdds}
                onChange={(e) => setDrawOdds(e.target.value)}
                className="input"
                placeholder="3.40"
              />
            </Field>
            <Field label="客胜赔率">
              <input
                type="number"
                step={0.01}
                min={1.01}
                value={awayOdds}
                onChange={(e) => setAwayOdds(e.target.value)}
                className="input"
                placeholder="3.60"
              />
            </Field>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={submitting}
                className="btn-primary inline-flex items-center gap-2 w-full justify-center"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                ) : (
                  <Calculator className="h-4 w-4" aria-hidden />
                )}
                <span>{submitting ? "分析中..." : "分析赔率价值"}</span>
              </button>
            </div>
          </form>
          {error ? (
            <div className="rounded-md border border-rose-500/30 bg-rose-500/5 px-3 py-2 text-[11.5px] text-rose-300">
              {error}
            </div>
          ) : null}
          {result ? (
            <div className="space-y-2">
              {!result.odds_available ? (
                <div className="rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-[11.5px] text-amber-200">
                  {result.value_signal?.reason || "缺少赔率数据。"}
                </div>
              ) : (
                <>
                  <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
                    {(["home", "draw", "away"] as const).map((k) => {
                      const r = ev?.[k];
                      const kk = kelly?.[k];
                      const name = k === "home" ? "主胜" : k === "draw" ? "平局" : "客胜";
                      return (
                        <div
                          key={k}
                          className={[
                            "rounded-md border px-3 py-2 text-[11.5px]",
                            r?.is_positive_ev
                              ? "border-emerald-500/35 bg-emerald-500/5"
                              : "border-ink-700/40 bg-ink-900/40",
                          ].join(" ")}
                        >
                          <div className="flex items-center justify-between">
                            <p className="font-semibold text-ink-100">{name}</p>
                            <p
                              className={[
                                "font-mono",
                                r?.is_positive_ev ? "text-emerald-400" : "text-rose-300",
                              ].join(" ")}
                            >
                              EV {fmtPctSigned(r?.ev ?? null, 2)}
                            </p>
                          </div>
                          <p className="mt-1 text-ink-400 font-mono">
                            Edge {fmtPctSigned(r?.edge ?? null, 2)} · 模型 {fmtPct(r?.model_probability ?? null)}
                          </p>
                          <p className="mt-0.5 text-ink-400 font-mono">
                            Kelly 暴露 {kk?.exposure_percent || "0.00%"} · 风险 {kk?.risk_level || "—"}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                  {signal ? (
                    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2 text-[11.5px]">
                      <p className="text-ink-300">
                        价值信号：<span className="font-semibold text-ink-100">
                          {SIGNAL_LABEL[signal.signal_level] || signal.signal_level}
                        </span>
                        {signal.best_value_outcome
                          ? `（${
                              signal.best_value_outcome === "H"
                                ? "主胜"
                                : signal.best_value_outcome === "D"
                                  ? "平局"
                                  : "客胜"
                            }）`
                          : ""}
                      </p>
                      {signal.reason ? (
                        <p className="mt-1 text-ink-400 leading-relaxed">{signal.reason}</p>
                      ) : null}
                    </div>
                  ) : null}
                  {result.explanation ? (
                    <details className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2 text-[11.5px]">
                      <summary className="cursor-pointer text-ink-300 font-semibold">展开详细解释</summary>
                      <p className="mt-2 text-ink-400 leading-relaxed whitespace-pre-wrap">
                        {result.explanation}
                      </p>
                    </details>
                  ) : null}
                </>
              )}
            </div>
          ) : null}
          <div className="rounded-md border border-rose-500/25 bg-rose-500/5 px-3 py-2 text-[11px] text-rose-200/85 flex items-start gap-2">
            <ShieldAlert className="h-3.5 w-3.5 mt-0.5" aria-hidden />
            <span>
              本结果仅为数据分析参考，**不构成投注建议**。Kelly 输出只称为理论资金暴露参考。
              历史回测结果不代表未来表现。
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <p className="label text-ink-300">{label}</p>
      {children}
    </div>
  );
}
