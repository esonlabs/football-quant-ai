"use client";

import { Loader2 } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

/**
 * A neutral loading indicator. Use inline or as a section placeholder.
 */
export function LoadingState({
  label,
  className = "",
}: {
  label?: string;
  className?: string;
}) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  const text = label ?? t("common.loading");
  return (
    <div
      className={`inline-flex items-center gap-2 text-sm text-ink-400 ${className}`}
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-4 w-4 animate-spin text-accent-homeGlow" aria-hidden />
      <span className={["font-medium text-ink-400", fontClass].join(" ")}>{text}</span>
    </div>
  );
}
