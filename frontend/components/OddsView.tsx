"use client";

import { useLanguage } from "@/lib/i18n";

export function OddsView({ children }: { children: React.ReactNode }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  return (
    <div className="space-y-5">
      <header>
        <h1 className={["text-2xl font-semibold text-ink-100", fontClass].join(" ")}>
          {t("odds.title")}
        </h1>
        <p className={["mt-1 text-sm text-ink-400", fontClass].join(" ")}>
          {t("odds.description")}
        </p>
        <p className={["mt-1 text-[11px] text-ink-500", fontClass].join(" ")}>
          {t("odds.disclaimer")}
        </p>
      </header>
      {children}
    </div>
  );
}
