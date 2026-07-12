"use client";

import type { ReactNode } from "react";
import { Navbar } from "./Navbar";
import { RiskDisclaimer } from "./RiskDisclaimer";
import { useLanguage } from "@/lib/i18n";

/**
 * Global page shell. The navbar sticks to the top; the content sits
 * inside a centred max-width container. The footer carries the
 * fixed disclaimer copy so it's always one click away.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  const footer = t("common.siteSubtitle");

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:py-8">
        {children}
      </main>
      <footer className="relative border-t border-white/8 bg-ink-925/80 backdrop-blur-sm">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-x-0 -top-px h-px bg-gradient-to-r from-transparent via-brand/50 to-transparent"
        />
        <div className="mx-auto w-full max-w-7xl px-4 py-6 space-y-3">
          <RiskDisclaimer compact />
          <p className={["text-xs text-ink-400 tracking-wide", fontClass].join(" ")}>
            <span className="font-heading font-bold text-ink-200">Football Quant AI</span>
            <span className="mx-2 text-ink-600">·</span>
            {footer}
            <span className="mx-2 text-ink-600">·</span>
            {t("home.tagline")}
          </p>
        </div>
      </footer>
    </div>
  );
}
