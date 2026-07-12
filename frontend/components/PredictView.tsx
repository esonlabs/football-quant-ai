"use client";

/**
 * PredictView
 *
 * 客户端包装：把 predict 页 header 中的硬编码中文字符串替换为 t()。
 * 实际的 PredictForm 在 server page 中传入。
 */

import { useLanguage } from "@/lib/i18n";

export function PredictView({ children }: { children: React.ReactNode }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  return (
    <div className="space-y-5">
      <header>
        <h1 className={["text-2xl font-semibold text-ink-100", fontClass].join(" ")}>
          {t("predict.title")}
        </h1>
        <p className={["mt-1 text-sm text-ink-400", fontClass].join(" ")}>
          {t("predict.description")}
        </p>
      </header>
      {children}
    </div>
  );
}
