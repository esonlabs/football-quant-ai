"use client";

/**
 * LanguageSwitcher
 *
 * 顶部导航里那颗 "中 / EN" 切换按钮。
 * - 单一按钮版：点击在 en ↔ zh 之间切换，标签显示"切换到 X"
 * - 展示当前 locale，可加 aria-label
 */

import { Languages } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { locale, setLocale } = useLanguage();
  const next = locale === "en" ? "zh" : "en";
  const label = locale === "en" ? "中文" : "EN";

  return (
    <button
      type="button"
      onClick={() => setLocale(next)}
      aria-label={`Switch language to ${label}`}
      className={[
        "relative inline-flex items-center gap-1.5 rounded-lg border border-ink-700/40 bg-ink-900/40",
        "text-xs font-semibold text-ink-200 hover:text-white hover:bg-ink-800/60",
        "transition-all duration-200",
        compact ? "px-2 py-1.5" : "px-2.5 py-1.5",
      ].join(" ")}
    >
      <Languages className="h-3.5 w-3.5" />
      <span className="font-mono tracking-wide">{label}</span>
    </button>
  );
}

export default LanguageSwitcher;
