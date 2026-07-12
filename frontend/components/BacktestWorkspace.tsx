"use client";

/**
 * 第五阶段：回测工作区（客户端组件）。
 *
 * 负责：
 * - 提交回测请求
 * - 拉取 metrics / predictions / report / calibration / comparison
 * - 把所有数据下发给各个展示组件
 *
 * 设计原则：
 * - 全部数据来自真实 API；不存任何 mock。
 * - 加载、错误、空状态有明确提示。
 * - 所有页面文案遵守免责声明，不出现赌博诱导。
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, FlaskConical, History, RefreshCw } from "lucide-react";
import {
  ApiError,
  getBacktestCalibration,
  getBacktestComparison,
  getBacktestMetrics,
  getBacktestPredictions,
  getBacktestReport,
  getBacktestRuns,
  runBacktest,
} from "@/lib/api";
import type {
  BacktestCalibrationResponse,
  BacktestComparisonResponse,
  BacktestMetric,
  BacktestModelId,
  BacktestPrediction,
  BacktestRunInfo,
  BacktestRunRequest,
  BacktestRunResponse,
  BacktestMetricsResponse,
  BacktestPredictionsResponse,
  BacktestReportResponse,
  CalibrationMethod,
  Competition,
} from "@/lib/types";
import { BacktestFilterPanel } from "@/components/BacktestFilterPanel";
import { BacktestSummaryCard } from "@/components/BacktestSummaryCard";
import { BacktestMetricTable } from "@/components/BacktestMetricTable";
import { BacktestResultChart } from "@/components/BacktestResultChart";
import { CalibrationChart } from "@/components/CalibrationChart";
import { ModelComparisonCard } from "@/components/ModelComparisonCard";
import { BacktestReportPanel } from "@/components/BacktestReportPanel";
import { LoadingState } from "@/components/LoadingState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { EmptyState } from "@/components/EmptyState";
import { useLanguage } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";

interface BacktestWorkspaceProps {
  competitions: Competition[];
  defaultCompetition: string;
  defaultSeasonStart: string;
  defaultSeasonEnd: string;
}

const DISCLAIMER =
  "历史回测结果不代表未来比赛一定准确。本结果仅为数据分析参考，不构成投注建议。";

export function BacktestWorkspace({
  competitions,
  defaultCompetition,
  defaultSeasonStart,
  defaultSeasonEnd,
}: BacktestWorkspaceProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeRun, setActiveRun] = useState<BacktestRunResponse | null>(null);
  const [runInfo, setRunInfo] = useState<BacktestRunInfo | null>(null);
  const [metrics, setMetrics] = useState<BacktestMetric[]>([]);
  const [comparison, setComparison] = useState<BacktestComparisonResponse | null>(null);
  const [calibrations, setCalibrations] = useState<BacktestCalibrationResponse | null>(null);
  const [report, setReport] = useState<BacktestReportResponse | null>(null);
  const [predictions, setPredictions] = useState<BacktestPredictionsResponse | null>(null);
  const [runs, setRuns] = useState<BacktestRunInfo[]>([]);
  const [onlyWrong, setOnlyWrong] = useState(false);
  const [selectedModel, setSelectedModel] = useState<BacktestModelId | "">("");

  const loadExistingRuns = useCallback(async () => {
    try {
      const resp = await getBacktestRuns(20);
      setRuns(resp.items);
    } catch (e) {
      // Non-fatal: list is optional.
      console.warn("Failed to load runs:", e);
    }
  }, []);

  useEffect(() => {
    void loadExistingRuns();
  }, [loadExistingRuns]);

  const refreshRunDetail = useCallback(async (runId: string) => {
    try {
      const [m, c, cal, r, p] = await Promise.all([
        getBacktestMetrics(runId),
        getBacktestComparison(runId),
        getBacktestCalibration(runId),
        getBacktestReport(runId),
        getBacktestPredictions(runId, { limit: 200 }),
      ]);
      setMetrics(m.metrics);
      setComparison(c);
      setCalibrations(cal);
      setReport(r);
      setPredictions(p);
    } catch (e) {
      console.error("Failed to refresh run detail:", e);
      setError(e instanceof ApiError ? e.message : "加载回测结果失败");
    }
  }, []);

  const handleSubmit = useCallback(
    async (payload: BacktestRunRequest) => {
      setSubmitting(true);
      setError(null);
      setActiveRun(null);
      setRunInfo(null);
      setMetrics([]);
      setComparison(null);
      setCalibrations(null);
      setReport(null);
      setPredictions(null);
      try {
        const resp = await runBacktest(payload);
        setActiveRun(resp);
        setRunInfo({
          run_id: resp.run_id,
          competition: payload.competition,
          season_start: payload.season_start,
          season_end: payload.season_end,
          models: payload.models,
          min_training_matches: payload.min_training_matches,
          calibration_method: payload.calibration_method,
          started_at: null,
          finished_at: null,
          status: resp.status,
          total_candidate_matches: resp.total_candidate_matches,
          tested_matches: resp.tested_matches,
          skipped_matches: resp.skipped_matches,
          best_model_by_log_loss: resp.best_model_by_log_loss,
          report_path: resp.report_path,
          notes: null,
        });
        await refreshRunDetail(resp.run_id);
        await loadExistingRuns();
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "回测请求失败");
      } finally {
        setSubmitting(false);
      }
    },
    [refreshRunDetail, loadExistingRuns],
  );

  const handleLoadRun = useCallback(
    async (runId: string) => {
      setError(null);
      try {
        const [m, c, cal, r, p] = await Promise.all([
          getBacktestMetrics(runId),
          getBacktestComparison(runId),
          getBacktestCalibration(runId),
          getBacktestReport(runId),
          getBacktestPredictions(runId, { limit: 200 }),
        ]);
        setMetrics(m.metrics);
        setComparison(c);
        setCalibrations(cal);
        setReport(r);
        setPredictions(p);
        // Build a runInfo shell from comparison's note
        const info = runs.find((x) => x.run_id === runId);
        if (info) {
          setRunInfo(info);
          setActiveRun({
            run_id: info.run_id,
            status: info.status,
            total_candidate_matches: info.total_candidate_matches,
            tested_matches: info.tested_matches,
            skipped_matches: info.skipped_matches,
            best_model_by_log_loss: info.best_model_by_log_loss,
            best_model_by_accuracy: null,
            best_model_by_brier: null,
            report_path: info.report_path,
            disclaimer: DISCLAIMER,
            note: null,
          });
        }
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "加载回测运行失败");
      }
    },
    [runs],
  );

  const predictionItems = useMemo<BacktestPrediction[]>(() => predictions?.items ?? [], [predictions]);
  const filteredPredictions = useMemo(() => {
    return predictionItems.filter((p) => {
      if (onlyWrong && p.is_correct !== false) return false;
      if (selectedModel && p.model_name !== selectedModel) return false;
      return true;
    });
  }, [predictionItems, onlyWrong, selectedModel]);

  const primaryCalibration = calibrations?.calibrations?.[0];
  const headlineBuckets = primaryCalibration?.buckets_before ?? [];

  return (
    <div className="space-y-5">
      <BacktestFilterPanel
        competitions={competitions}
        defaultCompetition={defaultCompetition}
        defaultSeasonStart={defaultSeasonStart}
        defaultSeasonEnd={defaultSeasonEnd}
        submitting={submitting}
        onSubmit={handleSubmit}
      />

      {error ? (
        <div className="card border-rose-500/30 bg-rose-500/5 px-4 py-3 text-sm text-rose-300 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 mt-0.5" aria-hidden />
          <div>
            <p className="font-semibold">回测请求失败</p>
            <p className="mt-0.5 text-[12px] leading-relaxed">{error}</p>
          </div>
        </div>
      ) : null}

      {submitting ? (
        <div className="card border-ink-700/60 bg-ink-850/50 px-4 py-3">
          <LoadingState label="正在运行回测（每场预测只使用赛前数据，请稍候）..." />
        </div>
      ) : null}

      {runInfo ? (
        <BacktestSummaryCard run={runInfo} metrics={metrics} />
      ) : null}

      {metrics.length > 0 ? (
        <>
          <BacktestMetricTable metrics={metrics} />
          <BacktestResultChart metrics={metrics} />
          {comparison ? <ModelComparisonCard comparison={comparison} /> : null}
          {calibrations && calibrations.calibrations.length > 0 ? (
            <CalibrationSection calibrations={calibrations} />
          ) : null}
          {report ? (
            <BacktestReportPanel markdown={report.report_markdown} disclaimer={report.disclaimer} />
          ) : null}
          <PredictionsSection
            items={filteredPredictions}
            onlyWrong={onlyWrong}
            onToggleOnlyWrong={() => setOnlyWrong((v) => !v)}
            selectedModel={selectedModel}
            onChangeModel={(m) => setSelectedModel(m as BacktestModelId | "")}
            total={predictions?.total ?? 0}
          />
        </>
      ) : !submitting ? (
        <EmptyState
          icon={<FlaskConical className="h-5 w-5" aria-hidden />}
          title="尚未运行回测"
          description={
            <p>
              上方填写参数后点击「运行回测」按钮，结果会出现在这里。
              <br />
              下方有历史回测运行列表，可点击加载查看详情。
            </p>
          }
        />
      ) : null}

      <ExistingRuns runs={runs} onLoad={handleLoadRun} onRefresh={loadExistingRuns} />

      <RiskDisclaimer />
    </div>
  );
}

function CalibrationSection({ calibrations }: { calibrations: BacktestCalibrationResponse }) {
  const { t } = useLanguage();
  return (
    <div className="space-y-3">
      {calibrations.calibrations.map((c) => (
        <div key={c.model_name} className="space-y-2">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <p className="text-sm font-bold text-ink-100">
              概率校准 · {modelCn(c.model_name)}{" "}
              <span className="text-[10.5px] text-ink-400 font-medium">
                （方法：{c.calibration_method}{" "}
                {c.enabled ? "· 已启用" : "· 未启用"}）
              </span>
            </p>
            <p className="text-[10.5px] text-ink-500">{c.note}</p>
          </div>
          {c.buckets_before.length > 0 ? (
            <CalibrationChart buckets={c.buckets_before} title="校准前分桶" />
          ) : null}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 text-[11.5px]">
            <CalibrationStat label={t("backtest.logLoss")} before={c.before.log_loss} after={c.after.log_loss} lower={true} />
            <CalibrationStat label={t("backtest.brierScore")} before={c.before.brier_score} after={c.after.brier_score} lower={true} />
            <CalibrationStat
              label={t("backtest.ece")}
              before={c.before.expected_calibration_error}
              after={c.after.expected_calibration_error}
              lower={true}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

function CalibrationStat({
  label,
  before,
  after,
  lower,
}: {
  label: string;
  before: number | null | undefined;
  after: number | null | undefined;
  lower: boolean;
}) {
  if (before == null && after == null) {
    return (
      <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
        <p className="text-[10.5px] uppercase tracking-wider text-ink-400">{label}</p>
        <p className="text-sm font-mono text-ink-200">—</p>
      </div>
    );
  }
  const delta = before != null && after != null ? (after - before) : null;
  let tone = "text-ink-200";
  if (delta !== null) {
    if (lower) {
      tone = delta < 0 ? "text-emerald-400" : delta > 0 ? "text-rose-400" : "text-ink-200";
    } else {
      tone = delta > 0 ? "text-emerald-400" : delta < 0 ? "text-rose-400" : "text-ink-200";
    }
  }
  return (
    <div className="rounded-md border border-ink-700/40 bg-ink-900/40 px-3 py-2">
      <p className="text-[10.5px] uppercase tracking-wider text-ink-400">{label}</p>
      <p className="text-sm font-mono text-ink-300">
        {before != null ? before.toFixed(3) : "—"} → {after != null ? after.toFixed(3) : "—"}
      </p>
      {delta !== null ? (
        <p className={`text-[10.5px] font-mono mt-0.5 ${tone}`}>
          {delta > 0 ? "+" : ""}
          {delta.toFixed(3)}（{lower ? "降更好" : "升更好"}）
        </p>
      ) : null}
    </div>
  );
}

function PredictionsSection({
  items,
  onlyWrong,
  onToggleOnlyWrong,
  selectedModel,
  onChangeModel,
  total,
}: {
  items: BacktestPrediction[];
  onlyWrong: boolean;
  onToggleOnlyWrong: () => void;
  selectedModel: BacktestModelId | "";
  onChangeModel: (m: string) => void;
  total: number;
}) {
  const { locale } = useLanguage();
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-700/50 px-4 py-3">
        <div>
          <h2 className="font-heading text-base font-bold text-ink-100">回测明细</h2>
          <p className="text-[11px] text-ink-400 mt-0.5">
            当前显示 {items.length} / 总 {total} 条（限 200 条，按时间升序）。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <label className="inline-flex items-center gap-1.5 text-ink-400">
            <span>模型</span>
            <select
              value={selectedModel}
              onChange={(e) => onChangeModel(e.target.value)}
              className="select !py-1 !text-[11px]"
            >
              <option value="">全部</option>
              <option value="elo">Elo</option>
              <option value="poisson">Poisson</option>
              <option value="dixon_coles">Dixon-Coles</option>
              <option value="ensemble">Ensemble</option>
              <option value="adaptive_ensemble">Adaptive</option>
              <option value="feature_adjusted_ensemble">Legacy FAE</option>
            </select>
          </label>
          <button
            type="button"
            onClick={onToggleOnlyWrong}
            className={[
              "rounded-md border px-2.5 py-1 font-semibold",
              onlyWrong
                ? "border-rose-500/40 bg-rose-500/10 text-rose-300"
                : "border-ink-700/55 bg-ink-900/50 text-ink-300 hover:text-ink-100",
            ].join(" ")}
          >
            {onlyWrong ? "只看未命中 ✓" : "只看未命中"}
          </button>
        </div>
      </div>
      <div className="max-h-[480px] overflow-y-auto">
        <table className="min-w-full text-[11.5px]">
          <thead className="bg-ink-900/50 text-ink-400 sticky top-0 backdrop-blur">
            <tr>
              <th className="px-3 py-2 text-left font-semibold">日期</th>
              <th className="px-3 py-2 text-left font-semibold">赛季</th>
              <th className="px-3 py-2 text-left font-semibold">主队</th>
              <th className="px-3 py-2 text-left font-semibold">客队</th>
              <th className="px-3 py-2 text-center font-semibold">真实</th>
              <th className="px-3 py-2 text-center font-semibold">预测</th>
              <th className="px-3 py-2 text-right font-semibold">主%</th>
              <th className="px-3 py-2 text-right font-semibold">平%</th>
              <th className="px-3 py-2 text-right font-semibold">客%</th>
              <th className="px-3 py-2 text-center font-semibold">命中</th>
              <th className="px-3 py-2 text-left font-semibold">模型</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={11} className="px-4 py-6 text-center text-ink-500">
                  没有匹配的预测。
                </td>
              </tr>
            ) : (
              items.map((p, idx) => (
                <tr
                  key={`${p.run_id}-${p.model_name}-${p.match_date}-${idx}`}
                  className={[
                    "border-t border-ink-700/30",
                    p.is_correct === false ? "bg-rose-500/[0.04]" : "hover:bg-ink-800/30",
                  ].join(" ")}
                >
                  <td className="px-3 py-1.5 text-ink-300 font-mono">{p.match_date ?? "—"}</td>
                  <td className="px-3 py-1.5 text-ink-300 font-mono">{p.season ?? "—"}</td>
                  <td className="px-3 py-1.5 text-ink-100">{translateName(p.home_team, locale) ?? "—"}</td>
                  <td className="px-3 py-1.5 text-ink-100">{translateName(p.away_team, locale) ?? "—"}</td>
                  <td className="px-3 py-1.5 text-center text-ink-200 font-mono">{p.actual_result ?? "—"}</td>
                  <td className="px-3 py-1.5 text-center text-ink-200 font-mono">{p.predicted_result ?? "—"}</td>
                  <td className="px-3 py-1.5 text-right text-ink-300 font-mono">
                    {p.home_win_probability !== null ? `${(p.home_win_probability * 100).toFixed(1)}` : "—"}
                  </td>
                  <td className="px-3 py-1.5 text-right text-ink-300 font-mono">
                    {p.draw_probability !== null ? `${(p.draw_probability * 100).toFixed(1)}` : "—"}
                  </td>
                  <td className="px-3 py-1.5 text-right text-ink-300 font-mono">
                    {p.away_win_probability !== null ? `${(p.away_win_probability * 100).toFixed(1)}` : "—"}
                  </td>
                  <td className="px-3 py-1.5 text-center">
                    {p.is_correct === true ? (
                      <span className="rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-1.5 py-0.5 text-[10px] font-bold">
                        命中
                      </span>
                    ) : p.is_correct === false ? (
                      <span className="rounded-full bg-rose-500/15 text-rose-300 border border-rose-500/30 px-1.5 py-0.5 text-[10px] font-bold">
                        未命中
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-3 py-1.5 text-ink-300">{modelCn(p.model_name)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ExistingRuns({
  runs,
  onLoad,
  onRefresh,
}: {
  runs: BacktestRunInfo[];
  onLoad: (runId: string) => void;
  onRefresh: () => void;
}) {
  const { locale } = useLanguage();
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <div className="flex items-center justify-between border-b border-ink-700/50 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <p className="text-sm font-bold text-ink-100">历史回测运行</p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="btn-secondary inline-flex items-center gap-1 text-[11px]"
        >
          <RefreshCw className="h-3 w-3" /> 刷新
        </button>
      </div>
      {runs.length === 0 ? (
        <p className="px-4 py-4 text-[12px] text-ink-400">
          尚无历史回测运行；运行一次后会自动出现在这里。
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-[11.5px]">
            <thead className="bg-ink-900/50 text-ink-400">
              <tr>
                <th className="px-3 py-2 text-left font-semibold">run_id</th>
                <th className="px-3 py-2 text-left font-semibold">联赛 / 赛季</th>
                <th className="px-3 py-2 text-left font-semibold">模型</th>
                <th className="px-3 py-2 text-right font-semibold">测试 / 跳过</th>
                <th className="px-3 py-2 text-right font-semibold">Log Loss 最佳</th>
                <th className="px-3 py-2 text-left font-semibold">状态</th>
                <th className="px-3 py-2 text-right font-semibold">操作</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.run_id} className="border-t border-ink-700/30 hover:bg-ink-800/30">
                  <td className="px-3 py-2 text-ink-200 font-mono">{r.run_id}</td>
                  <td className="px-3 py-2 text-ink-200">
                    {translateName(r.competition, locale)} · {r.season_start}–{r.season_end}
                  </td>
                  <td className="px-3 py-2 text-ink-300">{r.models.map((m) => modelCn(m)).join(", ")}</td>
                  <td className="px-3 py-2 text-right text-ink-200 font-mono">
                    {Math.round(r.tested_matches / Math.max(r.models.length, 1))} /{" "}
                    {Math.round(r.skipped_matches / Math.max(r.models.length, 1))}
                  </td>
                  <td className="px-3 py-2 text-right text-ink-200">
                    {r.best_model_by_log_loss ? modelCn(r.best_model_by_log_loss) : "—"}
                  </td>
                  <td className="px-3 py-2 text-ink-300">{r.status}</td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => onLoad(r.run_id)}
                      className="text-accent-homeGlow hover:underline text-[11px] font-semibold"
                    >
                      查看
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function modelCn(name: string): string {
  return (
    {
      elo: "Elo",
      poisson: "Poisson",
      dixon_coles: "Dixon-Coles",
      ensemble: "Ensemble",
      adaptive_ensemble: "Adaptive",
      feature_adjusted_ensemble: "Legacy FAE",
    } as Record<string, string>
  )[name] || name;
}
