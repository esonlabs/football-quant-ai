"use client";

import { Check, X } from "lucide-react";
import type { CoverageSummary } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

interface Row {
  label: string;
  value: boolean;
  hint?: string;
}

export function CoveragePanel({ summary }: { summary: CoverageSummary }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  const rows: Row[] = [
    {
      label: t("coverage.worldCupData"),
      value: summary.has_worldcup_data,
      hint: t("coverage.worldCupDataHint"),
    },
    {
      label: t("coverage.top5LeaguesData"),
      value: summary.has_league_data,
      hint: t("coverage.top5LeaguesDataHint"),
    },
    {
      label: t("coverage.oddsData"),
      value: summary.has_odds,
      hint: t("coverage.oddsDataHint"),
    },
    {
      label: t("coverage.xg"),
      value: summary.has_xg,
      hint: t("coverage.xgHint"),
    },
    {
      label: t("coverage.injuries"),
      value: summary.has_injuries,
      hint: t("coverage.injuriesHint"),
    },
    {
      label: t("coverage.lineups"),
      value: summary.has_lineups,
      hint: t("coverage.lineupsHint"),
    },
  ];
  return (
    <div className="card divide-y divide-ink-700/40 border-ink-700/50 overflow-hidden shadow-glass">
      {rows.map((row) => (
        <div
          key={row.label}
          className="flex items-center justify-between gap-3 px-4.5 py-3.5 hover:bg-ink-800/30 transition-colors duration-150"
        >
          <div>
            <p className={["text-sm font-semibold text-ink-200", fontClass].join(" ")}>
              {row.label}
            </p>
            {row.hint ? (
              <p className={["text-xs text-ink-500 font-medium mt-0.5", fontClass].join(" ")}>
                {row.hint}
              </p>
            ) : null}
          </div>
          {row.value ? (
            <span className="badge bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.1)]">
              <Check className="h-3.5 w-3.5" /> {t("coverage.covered")}
            </span>
          ) : (
            <span className="badge bg-rose-500/10 text-rose-400 border border-rose-500/20">
              <X className="h-3.5 w-3.5" /> {t("coverage.notCovered")}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}
