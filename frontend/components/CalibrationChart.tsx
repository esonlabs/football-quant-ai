"use client";

/**
 * 第五阶段：概率分桶校准图。
 * 用柱状+折线展示：平均置信度 vs 实际命中率 vs 校准差值。
 */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CalibrationBucket } from "@/lib/types";

function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function CalibrationChart({
  buckets,
  title = "概率校准分桶",
}: {
  buckets: CalibrationBucket[];
  title?: string;
}) {
  if (buckets.length === 0 || buckets.every((b) => b.match_count === 0)) {
    return (
      <div className="card p-5 text-sm text-ink-400">
        暂无校准分桶数据。
      </div>
    );
  }
  const data = buckets
    .filter((b) => b.match_count > 0)
    .map((b) => ({
      bucket: b.bucket,
      n: b.match_count,
      confidence: (b.average_confidence ?? 0) * 100,
      accuracy: (b.actual_accuracy ?? 0) * 100,
      gap: (b.calibration_gap ?? 0) * 100,
    }));
  return (
    <div className="card p-4 border-ink-700/60 bg-ink-850/50">
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-2">
        <p className="label text-ink-300">{title}</p>
        <p className="text-[11px] text-ink-500">
          置信度柱 = 模型平均预测概率；命中率柱 = 该桶实际命中率；折线 = 校准差值（正=过度自信）。
        </p>
      </div>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#312e81" opacity={0.35} />
            <XAxis dataKey="bucket" tick={{ fill: "#94a3b8", fontSize: 11 }} />
            <YAxis
              yAxisId="left"
              tick={{ fill: "#94a3b8", fontSize: 11 }}
              tickFormatter={(v: number) => `${v.toFixed(0)}%`}
            />
            <YAxis
              yAxisId="right"
              orientation="right"
              tick={{ fill: "#94a3b8", fontSize: 11 }}
              tickFormatter={(v: number) => `${v.toFixed(0)}%`}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#0b1024",
                border: "1px solid #312e81",
                fontSize: 11,
              }}
              formatter={(v: number) => `${v.toFixed(1)}%`}
            />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            <Bar yAxisId="left" dataKey="confidence" name="平均置信度" fill="#6366f1" />
            <Bar yAxisId="left" dataKey="accuracy" name="实际命中率" fill="#10b981" />
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="gap"
              name="校准差值"
              stroke="#f59e0b"
              strokeWidth={2}
              dot={{ r: 3 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="text-[11px] text-ink-500 mt-2 leading-relaxed">
        当 <span className="text-amber-300">校准差值</span> 持续为正时，
        模型在该区间的预测概率偏高（即偏自信）；差值若为负则偏保守。
        本图数据来自历史回测样本，**不代表未来一定命中**。
      </p>
    </div>
  );
}
