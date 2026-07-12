"use client";

import { useLanguage } from "@/lib/i18n";

export function BacktestView({ children }: { children: React.ReactNode }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  return (
    <div className="space-y-5">
      <header>
        <h1 className={["text-2xl font-semibold text-ink-100", fontClass].join(" ")}>
          {t("backtest.title")}
        </h1>
        <p className={["mt-1 text-sm text-ink-400", fontClass].join(" ")}>
          {t("backtest.description")}
        </p>
      </header>
      {children}
    </div>
  );
}
