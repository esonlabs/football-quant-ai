"use client";

/**
 * 固定赔率分析风险提示组件。
 * 出现在所有赔率分析相关页面的关键位置。
 */
import { AlertTriangle, ShieldAlert } from "lucide-react";

export function OddsRiskDisclaimer({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={[
        "rounded-xl border border-rose-500/25 bg-rose-500/5 text-rose-200",
        "shadow-[0_0_15px_rgba(244,63,94,0.05)]",
        compact ? "px-3.5 py-2.5 text-[11px]" : "px-4.5 py-3.5 text-xs",
      ].join(" ")}
      role="note"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0 text-rose-400" aria-hidden />
        <div>
          <p className="font-heading font-extrabold uppercase tracking-wider text-rose-200">
            风险与免责声明
          </p>
          <p className="mt-1 leading-relaxed text-rose-200/85 font-medium">
            本页面仅用于足球数据研究与概率分析。EV、Edge、Kelly 等指标均为理论量化指标，**不构成投注建议**。
            Kelly 输出只称为理论资金暴露参考，不构成任何实操建议。历史回测结果不代表未来表现。
            请谨慎理解模型输出，不要将其作为任何保证性决策依据。
          </p>
          <p className="mt-1.5 text-[10.5px] text-rose-300/70 font-medium flex items-center gap-1.5">
            <ShieldAlert className="h-3 w-3" aria-hidden />
            系统不会伪造赔率，不会用任何默认值填充缺失的赔率字段。
          </p>
        </div>
      </div>
    </div>
  );
}
