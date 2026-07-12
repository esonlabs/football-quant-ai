"use client";

/**
 * 第五阶段：模型对比柱状图。
 * 展示 Accuracy / Log Loss / Brier 三组柱状对比。
 */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BacktestMetric } from "@/lib/types";

const MODEL_CN: Record<string, string> = {
  elo: "Elo",
  poisson: "Poisson",
  dixon_coles: "Dixon-Coles",
  ensemble: "Ensemble",
  adaptive_ensemble: "Adaptive",
  feature_adjusted_ensemble: "Legacy FAE",
};

const COLORS = ["#6366f1", "#8b5cf6", "#ec4899", "#10b981", "#f59e0b"];

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(1)}%`;
}

function fmtFloat(v: number): string {
  return v.toFixed(3);
}

export function BacktestResultChart({ metrics }: { metrics: BacktestMetric[] }) {
  if (metrics.length === 0) {
    return (
      <div className="card p-5 text-sm text-ink-400">
        暂无对比数据。
      </div>
    );
  }
  const accData = metrics.map((m, i) => ({
    name: MODEL_CN[m.model_name] || m.model_name,
    accuracy: m.accuracy ?? 0,
    fill: COLORS[i % COLORS.length],
  }));
  const lossData = metrics.map((m, i) => ({
    name: MODEL_CN[m.model_name] || m.model_name,
    log_loss: m.log_loss ?? 0,
    brier: m.brier_score ?? 0,
  }));
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <div className="card p-4 border-ink-700/60 bg-ink-850/50">
        <p className="label text-ink-300 mb-2">各模型 Accuracy 对比</p>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={accData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#312e81" opacity={0.35} />
              <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <YAxis
                domain={[0, 1]}
                tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
                tick={{ fill: "#94a3b8", fontSize: 11 }}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0b1024",
                  border: "1px solid #312e81",
                  fontSize: 11,
                }}
                formatter={(v: number) => fmtPct(v)}
              />
              <Bar dataKey="accuracy" name="Accuracy">
                {accData.map((d, i) => (
                  <Cell key={i} fill={d.fill} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      <div className="card p-4 border-ink-700/60 bg-ink-850/50">
        <p className="label text-ink-300 mb-2">Log Loss / Brier Score 对比（越低越好）</p>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={lossData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#312e81" opacity={0.35} />
              <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0b1024",
                  border: "1px solid #312e81",
                  fontSize: 11,
                }}
                formatter={(v: number) => fmtFloat(v)}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
              <Bar dataKey="log_loss" name="Log Loss" fill="#8b5cf6" />
              <Bar dataKey="brier" name="Brier" fill="#ec4899" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
