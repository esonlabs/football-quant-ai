"use client";

/**
 * 第五阶段：回测参数表单。
 *
 * 字段：
 * - competition
 * - season_start / season_end
 * - models（多选）
 * - min_training_matches
 * - calibration_method
 * - calibration_train_fraction（仅在选择非 none 时展示）
 *
 * 提交时由父级页面调用 onSubmit(payload)。
 */
import { useEffect, useState } from "react";
import { Loader2, PlayCircle, RotateCcw } from "lucide-react";
import type {
  BacktestModelId,
  BacktestRunRequest,
  CalibrationMethod,
  Competition,
} from "@/lib/types";
import { useLanguage } from "@/lib/i18n";
import { translateName } from "@/lib/i18n/names";

interface ModelOption {
  value: BacktestModelId;
  labelKey: string;
  helpKey: string;
}

interface CalibrationOption {
  value: CalibrationMethod;
  labelKey: string;
  helpKey: string;
}

const MODEL_OPTIONS: ModelOption[] = [
  { value: "elo", labelKey: "backtest.modelElo", helpKey: "backtest.modelEloHelp" },
  { value: "poisson", labelKey: "backtest.modelPoisson", helpKey: "backtest.modelPoissonHelp" },
  { value: "dixon_coles", labelKey: "backtest.modelDixonColes", helpKey: "backtest.modelDixonColesHelp" },
  { value: "ensemble", labelKey: "backtest.modelEnsemble", helpKey: "backtest.modelEnsembleHelp" },
  { value: "adaptive_ensemble", labelKey: "backtest.modelAdaptive", helpKey: "backtest.modelAdaptiveHelp" },
  { value: "feature_adjusted_ensemble", labelKey: "backtest.modelFAE", helpKey: "backtest.modelFAEHelp" },
];

const CALIBRATION_OPTIONS: CalibrationOption[] = [
  { value: "none", labelKey: "backtest.calibrationNone", helpKey: "backtest.calibrationNoneHelp" },
  { value: "temperature_scaling", labelKey: "backtest.calibrationTemperature", helpKey: "backtest.calibrationTemperatureHelp" },
  { value: "platt_scaling", labelKey: "backtest.calibrationPlatt", helpKey: "backtest.calibrationPlattHelp" },
  { value: "isotonic_regression", labelKey: "backtest.calibrationIsotonic", helpKey: "backtest.calibrationIsotonicHelp" },
];

interface BacktestFilterPanelProps {
  competitions: Competition[];
  defaultCompetition: string;
  defaultSeasonStart: string;
  defaultSeasonEnd: string;
  submitting: boolean;
  onSubmit: (payload: BacktestRunRequest) => void;
}

export function BacktestFilterPanel({
  competitions,
  defaultCompetition,
  defaultSeasonStart,
  defaultSeasonEnd,
  submitting,
  onSubmit,
}: BacktestFilterPanelProps) {
  const { t, locale } = useLanguage();
  const [competition, setCompetition] = useState<string>(defaultCompetition);
  const [seasonStart, setSeasonStart] = useState<string>(defaultSeasonStart);
  const [seasonEnd, setSeasonEnd] = useState<string>(defaultSeasonEnd);
  const [models, setModels] = useState<BacktestModelId[]>([
    "ensemble",
    "adaptive_ensemble",
  ]);
  const [minTraining, setMinTraining] = useState<number>(100);
  const [calibration, setCalibration] = useState<CalibrationMethod>("none");
  const [trainFraction, setTrainFraction] = useState<number>(0.5);

  // Dynamic default seasons based on competition format (World Cup vs regular leagues)
  useEffect(() => {
    if (competition === "World Cup") {
      setSeasonStart("2018");
      setSeasonEnd("2026");
    } else {
      setSeasonStart("2018-2019");
      setSeasonEnd("2023-2024");
    }
  }, [competition]);

  const toggleModel = (m: BacktestModelId) => {
    setModels((cur) => (cur.includes(m) ? cur.filter((x) => x !== m) : [...cur, m]));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!competition || !seasonStart || !seasonEnd || models.length === 0) return;
    onSubmit({
      competition,
      season_start: seasonStart,
      season_end: seasonEnd,
      models,
      min_training_matches: Math.max(10, Math.min(5000, Math.floor(minTraining))),
      calibration_method: calibration,
      calibration_train_fraction: Math.max(0.1, Math.min(0.9, trainFraction)),
    });
  };

  const reset = () => {
    setCompetition(defaultCompetition);
    setSeasonStart(defaultSeasonStart);
    setSeasonEnd(defaultSeasonEnd);
    setModels(["ensemble", "adaptive_ensemble"]);
    setMinTraining(100);
    setCalibration("none");
    setTrainFraction(0.5);
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="card space-y-5 p-5 border-ink-700/60 bg-ink-850/50 shadow-glass"
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Field label={t("backtest.selectCompetition")}>
          <select
            value={competition}
            onChange={(e) => setCompetition(e.target.value)}
            className="select"
          >
            {competitions.length === 0 ? (
              <option value="">暂无联赛</option>
            ) : null}
            {competitions.map((c) => (
              <option key={c.competition} value={c.competition}>
                {translateName(c.competition, locale)}（{c.match_count} 场）
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("backtest.seasonStart")}>
          <input
            value={seasonStart}
            onChange={(e) => setSeasonStart(e.target.value)}
            placeholder="2018-2019"
            className="input"
          />
        </Field>
        <Field label={t("backtest.seasonEnd")}>
          <input
            value={seasonEnd}
            onChange={(e) => setSeasonEnd(e.target.value)}
            placeholder="2023-2024"
            className="input"
          />
        </Field>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Field
          label="最小训练样本数"
          hint="每场预测时，赛前历史比赛至少需要多少场；不足的比赛会被跳过。"
        >
          <input
            type="number"
            min={10}
            max={5000}
            value={minTraining}
            onChange={(e) => setMinTraining(parseInt(e.target.value || "100", 10))}
            className="input"
          />
        </Field>
        <Field label={t("backtest.calibration")} hint={t("backtest.calibrationNoneHelp")}>
          <select
            value={calibration}
            onChange={(e) => setCalibration(e.target.value as CalibrationMethod)}
            className="select"
          >
            {CALIBRATION_OPTIONS.map((c) => (
              <option key={c.value} value={c.value}>
                {t(c.labelKey)}
              </option>
            ))}
          </select>
        </Field>
        {calibration !== "none" ? (
          <Field
            label="校准训练集比例"
            hint="按时间先后划分的早期样本比例；越低越保守。"
          >
            <input
              type="number"
              min={0.1}
              max={0.9}
              step={0.05}
              value={trainFraction}
              onChange={(e) => setTrainFraction(parseFloat(e.target.value || "0.5"))}
              className="input"
            />
          </Field>
        ) : (
          <Field label="说明">
            <p className="text-[11px] text-ink-400 leading-relaxed">
              校准仅基于训练区间（按时间先后的早期样本），
              不会使用未来比赛作为校准器输入。
            </p>
          </Field>
        )}
      </div>

      <div>
        <p className="label text-ink-300 mb-2">参与回测的模型（可多选）</p>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {MODEL_OPTIONS.map((opt) => {
            const active = models.includes(opt.value);
            return (
              <button
                type="button"
                key={opt.value}
                onClick={() => toggleModel(opt.value)}
                className={[
                  "rounded-lg border px-3 py-2.5 text-left transition-all",
                  active
                    ? "border-accent-home/45 bg-accent-home/10 text-accent-homeGlow shadow-[0_0_12px_rgba(99,102,241,0.12)]"
                    : "border-ink-700/55 bg-ink-900/40 text-ink-400 hover:border-ink-600/70 hover:text-ink-200",
                ].join(" ")}
                aria-pressed={active}
              >
                <p className="text-xs font-bold tracking-wide">{t(opt.labelKey)}</p>
                <p className="text-[10.5px] mt-0.5 text-ink-400 font-medium leading-relaxed">
                  {t(opt.helpKey)}
                </p>
              </button>
            );
          })}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="submit"
          disabled={submitting || models.length === 0 || !competition}
          className="btn-primary inline-flex items-center gap-2"
        >
          {submitting ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          ) : (
            <PlayCircle className="h-4 w-4" aria-hidden />
          )}
          <span>{submitting ? "回测中..." : t("backtest.runBacktest")}</span>
        </button>
        <button
          type="button"
          onClick={reset}
          className="btn-secondary inline-flex items-center gap-1.5"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden />
          <span>重置</span>
        </button>
        <p className="text-[11px] text-ink-500 ml-auto leading-relaxed">
          回测会遍历该联赛所有已结束比赛，对每场只使用赛前数据生成预测。
          通常需要 30 秒到 3 分钟。
        </p>
      </div>
    </form>
  );
}

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <p className="label text-ink-300">{label}</p>
      {children}
      {hint ? <p className="text-[10.5px] text-ink-500 leading-relaxed">{hint}</p> : null}
    </div>
  );
}
