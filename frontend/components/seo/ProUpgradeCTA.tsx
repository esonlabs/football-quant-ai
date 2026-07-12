import Link from "next/link";
import { Crown } from "lucide-react";

export function ProUpgradeCTA({ locale = "en" }: { locale?: "zh" | "en" }) {
  return (
    <section className="rounded-xl border border-accent-draw bg-gradient-to-br from-ink-900 to-ink-850 p-5">
      <div className="mb-2 inline-flex items-center gap-1 rounded-full bg-accent-draw/20 px-2 py-0.5 text-[11px] uppercase tracking-wide text-accent-drawGlow">
        <IconContainer locale={locale} />
      </div>
      <h3 className="text-base font-semibold text-ink-100">
        {locale === "zh" ? "解锁完整的模型分析" : "Unlock full model-based analysis"}
      </h3>
      <p className="mt-2 text-sm text-ink-300">
        {locale === "zh"
          ? "Pro 会员可获得更长的数据回测窗口、时间衰减 Elo 评分、特征层概率调整、增强数据集成以及完整的 PDF 报告。Pro 服务仅用于足球数据研究，不构成投注建议。"
          : "Pro members get larger backtest windows, time-decayed Elo, feature-layer probability adjustments, enrichment data integration and full PDF reports. Pro is for football data research, not betting advice."}
      </p>
      <div className="mt-3 flex flex-wrap gap-3">
        <Link
          href="/pricing"
          className="inline-flex items-center gap-1 rounded-md bg-accent-draw px-3 py-1.5 text-sm font-medium text-ink-950 hover:bg-accent-drawGlow"
        >
          {locale === "zh" ? "查看套餐与定价" : "See pricing"}
        </Link>
        <Link
          href="/predict"
          className="inline-flex items-center gap-1 rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-200 hover:border-accent-draw"
        >
          {locale === "zh" ? "体验预测器" : "Try the predictor"}
        </Link>
      </div>
    </section>
  );
}

function IconContainer({ locale }: { locale: "zh" | "en" }) {
  return (
    <>
      <Crown className="h-3 w-3" /> {locale === "zh" ? "专业版" : "Pro"}
    </>
  );
}
