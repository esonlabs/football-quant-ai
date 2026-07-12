"use client";
import * as React from "react";
import { DISCLAIMER_TEXT, DISCLAIMER_TEXT_EN } from "@/lib/compliance";
import { useLanguage } from "@/lib/i18n";

export function DisclaimerBlock({
  text,
  title,
}: {
  text?: string;
  title?: string;
}) {
  const { t, locale } = useLanguage();
  return (
    <section
      role="note"
      aria-label="data disclaimer"
      className="rounded-xl border border-ink-700 bg-ink-900 p-4 text-xs leading-relaxed text-ink-400"
    >
      <h4 className="mb-1 text-[11px] font-semibold uppercase tracking-widest text-ink-300">
        {title || t("seo.disclaimer")}
      </h4>
      <p>{text || (locale === "zh" ? DISCLAIMER_TEXT : DISCLAIMER_TEXT_EN)}</p>
    </section>
  );
}
