"use client";

import { useState } from "react";
import { AlertTriangle, ShieldCheck } from "lucide-react";
import { DISCLAIMER_TEXT } from "@/lib/compliance";
import { ackDisclaimer } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";

export function DisclaimerModal({
  open,
  version = "v1.0",
  onClose,
}: {
  open: boolean;
  version?: string;
  onClose: () => void;
}) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  if (!open) return null;

  const accept = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await ackDisclaimer(version);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("common.loading"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="card max-w-xl w-full border-amber-500/30 bg-ink-900/95 p-6 space-y-4 shadow-glass">
        <header className="flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 text-amber-400" />
          <h2 className={["font-heading text-lg font-bold text-ink-100", fontClass].join(" ")}>
            {t("disclaimer.title")}
          </h2>
        </header>
        <p className={["text-sm text-ink-300 leading-relaxed", fontClass].join(" ")}>
          {DISCLAIMER_TEXT}
        </p>
        <ul className={["text-xs text-ink-400 list-disc pl-5 space-y-1", fontClass].join(" ")}>
          <li>{t("disclaimer.bullet1")}</li>
          <li>{t("disclaimer.bullet2")}</li>
          <li>{t("disclaimer.bullet3")}</li>
        </ul>
        {error ? <p className="text-xs text-rose-300">{error}</p> : null}
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={accept}
            disabled={submitting}
            className="btn-primary"
          >
            <ShieldCheck className="h-4 w-4" />
            {submitting ? t("common.loading") : t("disclaimer.accept")}
          </button>
        </div>
      </div>
    </div>
  );
}
