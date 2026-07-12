"use client";

import Link from "next/link";
import { ArrowLeft, Home } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

export default function NotFound() {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 text-ink-100">
      <div className="w-full max-w-xl rounded-2xl border border-ink-700 bg-ink-900 p-8 text-center">
        <div className="text-xs uppercase tracking-widest text-accent-homeGlow">
          404
        </div>
        <h1 className={["mt-2 font-heading text-3xl font-semibold", fontClass].join(" ")}>
          {t("notFound.title")}
        </h1>
        <p className={["mt-3 text-sm text-ink-300", fontClass].join(" ")}>
          {t("notFound.description")}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-md bg-accent-home px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-homeGlow"
          >
            <Home className="h-4 w-4" /> {t("notFound.backHome")}
          </Link>
          <Link
            href="/tools"
            className="inline-flex items-center gap-1 rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-200 hover:border-accent-home"
          >
            {t("nav.tools")}
          </Link>
          <Link
            href="/guides"
            className="inline-flex items-center gap-1 rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-200 hover:border-accent-home"
          >
            <ArrowLeft className="h-4 w-4" /> {t("nav.guides")}
          </Link>
        </div>
      </div>
    </div>
  );
}
