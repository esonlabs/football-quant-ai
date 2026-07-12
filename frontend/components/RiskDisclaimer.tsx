"use client";

import { AlertTriangle } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

/**
 * A single, fixed disclaimer shown in many places. We deliberately use
 * restrained copy: no gambling hype, no promises.
 */
export function RiskDisclaimer({ compact = false }: { compact?: boolean }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  return (
    <div
      className={[
        "rounded-xl border border-amber-500/20 bg-amber-500/5 text-amber-300 shadow-[0_0_12px_rgba(245,158,11,0.03)]",
        compact ? "px-3.5 py-2.5 text-[11px]" : "px-4.5 py-3.5 text-xs",
      ].join(" ")}
      role="note"
    >
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="mt-0.5 h-4 w-4 flex-shrink-0 text-amber-400" aria-hidden />
        <div>
          <p className={["font-heading font-extrabold uppercase tracking-wider text-amber-200", fontClass].join(" ")}>
            {t("riskDisclaimer.title")}
          </p>
          <p className={["mt-1 leading-relaxed text-amber-300/80 font-medium", fontClass].join(" ")}>
            {t("riskDisclaimer.body")}
          </p>
        </div>
      </div>
    </div>
  );
}
