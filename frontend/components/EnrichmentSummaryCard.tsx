"use client";

/**
 * 预测结果下方的"增强数据摘要"模块。
 * 当后端返回的 PredictionResponse 携带 enrichment_summary /
 * enrichment_adjustment / enrichment_quality 时，会在预测结果
 * 下方展开。
 */
import { ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import { useState } from "react";
import type { PredictionResponse } from "@/lib/types";
import { InjuryImpactCard } from "@/components/InjuryImpactCard";
import type { EnrichmentQualityFE } from "@/lib/types";
import { OddsRiskDisclaimer } from "@/components/OddsRiskDisclaimer";

function EnrichmentAdjustmentCard({
  adj,
  quality: _quality,
}: {
  adj: unknown;
  quality: EnrichmentQualityFE | null;
}) {
  if (!adj) return null;
  return (
    <div className="rounded-md border border-indigo-500/30 bg-indigo-500/5 px-3 py-2 text-[12px] text-indigo-200/85">
      特征层概率校准已生效（详见预测结果中的概率修正卡片）。
    </div>
  );
}

export function EnrichmentSummaryCard({ prediction }: { prediction: PredictionResponse }) {
  const [open, setOpen] = useState(true);
  const summary = prediction.enrichment_summary;
  const quality = prediction.enrichment_quality;
  const hasAny =
    summary &&
    (summary.has_injuries ||
      summary.has_lineups ||
      summary.has_live_odds ||
      summary.has_xg);
  return (
    <div className="card border-ink-700/60 bg-ink-850/50 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left"
        aria-expanded={open}
      >
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-accent-homeGlow" aria-hidden />
          <p className="text-sm font-bold text-ink-100">增强数据摘要</p>
          <span className="rounded-full bg-indigo-500/10 text-indigo-300 border border-indigo-500/30 px-1.5 py-0.5 text-[9.5px] font-bold">
            伤停 / 阵容 / 实时赔率 / xG
          </span>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-ink-400">
          <span>{open ? "收起" : "展开"}</span>
          {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </div>
      </button>
      {open ? (
        <div className="border-t border-ink-700/50 px-4 py-4 space-y-3">
          {!hasAny ? (
            <div className="rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-[12px] text-amber-200/85">
              当前未获取到增强数据，本次预测仅使用历史赛果、滚动特征和基础模型。
            </div>
          ) : null}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <InjuryImpactCard summary={summary ?? null} />
          </div>
          {prediction.enrichment_adjustment ? (
            <EnrichmentAdjustmentCard
              adj={prediction.enrichment_adjustment}
              quality={quality ?? null}
            />
          ) : null}
          {quality?.note ? (
            <p className="text-[11px] text-ink-500 leading-relaxed">
              数据质量提醒：{quality.note}
            </p>
          ) : null}
          <OddsRiskDisclaimer compact />
        </div>
      ) : null}
    </div>
  );
}
