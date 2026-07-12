"use client";

/**
 * CoverageView
 *
 * 把 coverage 页面里所有硬编码中文文本替换为 t()。
 * 数据由 server page 传入。
 */

import { CoveragePanel } from "@/components/CoveragePanel";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import { useLanguage } from "@/lib/i18n";
import type { CoverageSummary } from "@/lib/types";

export interface CoverageViewProps {
  summary: CoverageSummary | null;
  reportMarkdown: string | null;
}

export function CoverageView({ summary, reportMarkdown }: CoverageViewProps) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header className="space-y-1">
        <h1 className={["font-heading text-2xl font-extrabold text-ink-100", fontClass].join(" ")}>
          {t("coverage.title")}
        </h1>
        <p className={["text-sm text-ink-400 font-medium", fontClass].join(" ")}>
          {t("coverage.description")}
        </p>
      </header>

      {summary ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section className="space-y-2">
            <h2 className={["font-heading text-xs font-bold uppercase tracking-wider text-ink-400", fontClass].join(" ")}>
              {t("coverage.fieldsSummary")}
            </h2>
            <CoveragePanel summary={summary} />
          </section>
          <section className="space-y-2">
            <h2 className={["font-heading text-xs font-bold uppercase tracking-wider text-ink-400", fontClass].join(" ")}>
              {t("coverage.knownLimitations")}
            </h2>
            <div className="card p-5 text-xs leading-relaxed text-ink-300 border-ink-700/50 bg-ink-850/60 shadow-glass">
              <ul className="list-disc space-y-2.5 pl-5 text-ink-400 font-medium">
                <li className={fontClass}>{t("coverage.limit1")}</li>
                <li className={fontClass}>{t("coverage.limit2")}</li>
                <li className={fontClass}>{t("coverage.limit3")}</li>
                <li className={fontClass}>{t("coverage.limit4")}</li>
                <li className={fontClass}>{t("coverage.limit5")}</li>
              </ul>
              <div className="mt-4 pt-3.5 border-t border-ink-700/35 text-[11px] text-ink-500 font-semibold uppercase tracking-wider">
                {t("coverage.commercialTitle")}：{t("coverage.commercialList")}
              </div>
            </div>
          </section>
        </div>
      ) : null}

      {reportMarkdown ? (
        <section className="space-y-2">
          <h2 className={["font-heading text-xs font-bold uppercase tracking-wider text-ink-400", fontClass].join(" ")}>
            {t("coverage.fullReport")}
          </h2>
          <pre className="card max-h-[480px] overflow-auto whitespace-pre-wrap break-words p-4.5 text-[11px] font-mono leading-relaxed text-ink-300 border-ink-700/60 bg-ink-950/70 shadow-inner">
            {reportMarkdown}
          </pre>
        </section>
      ) : null}

      <RiskDisclaimer />
    </div>
  );
}
