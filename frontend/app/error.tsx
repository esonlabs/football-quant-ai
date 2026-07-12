"use client";
import Link from "next/link";
import { useEffect } from "react";
import { AlertTriangle, Home, RotateCw } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  useEffect(() => {
    if (typeof window !== "undefined") {
      // eslint-disable-next-line no-console
      console.warn("client error boundary fired");
    }
  }, [error]);
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 text-ink-100">
      <div className="w-full max-w-xl rounded-2xl border border-ink-700 bg-ink-900 p-8 text-center">
        <div className="mx-auto inline-flex h-10 w-10 items-center justify-center rounded-full bg-rose-500/10 text-rose-300">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <h1 className={["mt-3 font-heading text-2xl font-semibold", fontClass].join(" ")}>
          {t("error.title")}
        </h1>
        <p className={["mt-2 text-sm text-ink-300", fontClass].join(" ")}>
          {t("error.description")}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <button
            type="button"
            onClick={() => reset()}
            className="inline-flex items-center gap-1 rounded-md bg-accent-home px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-homeGlow"
          >
            <RotateCw className="h-4 w-4" /> {t("error.retry")}
          </button>
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-200 hover:border-accent-home"
          >
            <Home className="h-4 w-4" /> {t("nav.home")}
          </Link>
        </div>
      </div>
    </div>
  );
}
