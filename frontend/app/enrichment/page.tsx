import { EnrichmentWorkspace } from "@/components/EnrichmentWorkspace";

export const dynamic = "force-dynamic";

export default function EnrichmentPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl font-semibold text-ink-100">增强数据</h1>
        <p className="mt-1 text-sm text-ink-400">
          查询并同步第三方增强数据：伤停、阵容、实时赔率、xG。这些数据将作为第七阶段修正层接入预测模型。
        </p>
        <p className="mt-1 text-[11px] text-ink-500">
          本结果仅为数据分析参考，**不构成投注建议**。所有数据来源与新鲜度都明确标注。
        </p>
      </header>
      <EnrichmentWorkspace />
    </div>
  );
}
