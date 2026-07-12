"use client";

/**
 * 特征质量卡片（Feature Quality）
 * 展示：
 *  - 可用历史比赛数
 *  - 各字段覆盖率（xG / 射门 / 角球 / 卡片）
 *  - 缺失特征组（xG、伤停、阵容等）
 *
 * 若 xG / 伤停 / 阵容缺失，给出明确提示。
 */

import type { FeatureQuality } from "@/lib/types";

const FREE_MISSING_LABEL: Record<string, string> = {
  xg: "xG（预期进球）",
  injuries: "伤停信息",
  lineups: "首发阵容",
};

function Badge({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span
      className={
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-medium " +
        (ok
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
          : "border-ink-700/40 bg-ink-800/30 text-ink-500")
      }
    >
      <span
        className={
          "h-1.5 w-1.5 rounded-full " + (ok ? "bg-emerald-400" : "bg-ink-600")
        }
      />
      {label}
    </span>
  );
}

export function FeatureQualityCard({
  quality,
}: {
  quality: FeatureQuality | null | undefined;
}) {
  if (!quality) {
    return (
      <div className="card p-5 border-ink-700/50 shadow-md">
        <h3 className="mb-3 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
          数据质量
        </h3>
        <p className="text-sm text-ink-500">暂无数据质量信息</p>
      </div>
    );
  }
  const missing = quality.missing_feature_groups ?? [];
  const freeMissing = missing.filter((g) => g in FREE_MISSING_LABEL);
  return (
    <div className="card p-5 border-ink-700/50 shadow-md">
      <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
        数据质量
      </h3>
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg border border-ink-700/40 bg-ink-950/30 p-3 text-center">
          <p className="label text-ink-400">主队样本</p>
          <p className="mt-1 font-mono font-black stat-num text-ink-200 text-lg">
            {quality.home_matches_available}
          </p>
        </div>
        <div className="rounded-lg border border-ink-700/40 bg-ink-950/30 p-3 text-center">
          <p className="label text-ink-400">客队样本</p>
          <p className="mt-1 font-mono font-black stat-num text-ink-200 text-lg">
            {quality.away_matches_available}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 mb-3">
        <Badge ok={quality.has_xg} label="xG" />
        <Badge ok={quality.has_shots} label="射门" />
        <Badge ok={quality.has_corners} label="角球" />
        <Badge ok={quality.has_cards} label="红黄牌" />
      </div>
      {freeMissing.length > 0 ? (
        <div className="mt-2 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-[11px] leading-relaxed text-amber-300/90">
          <p className="font-bold mb-1">免费公开数据源未提供</p>
          <p>
            {freeMissing.map((g) => FREE_MISSING_LABEL[g] ?? g).join("、")}
            ，因此本次模型未纳入这些因素。
          </p>
        </div>
      ) : (
        <p className="text-[11px] text-ink-500">本次使用的字段覆盖率较好。</p>
      )}
    </div>
  );
}
