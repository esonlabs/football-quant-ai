"use client";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

export function SignupCTA({
  title,
  description,
  primaryHref = "/login",
  primaryLabel,
}: {
  title?: string;
  description?: string;
  primaryHref?: string;
  primaryLabel?: string;
}) {
  const { t } = useLanguage();
  return (
    <section className="rounded-xl border border-ink-700 bg-gradient-to-br from-ink-900 to-ink-850 p-5">
      <h3 className="text-base font-semibold text-ink-100">{title || t("seo.ctaTitle")}</h3>
      <p className="mt-2 text-sm text-ink-300">{description || t("seo.ctaDesc")}</p>
      <div className="mt-3 flex flex-wrap gap-3">
        <Link
          href={primaryHref}
          className="inline-flex items-center gap-1 rounded-md bg-accent-home px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-homeGlow"
        >
          {primaryLabel || t("seo.ctaPrimary")}
          <ArrowRight className="h-4 w-4" />
        </Link>
        <Link
          href="/tools"
          className="inline-flex items-center gap-1 rounded-md border border-ink-600 px-3 py-1.5 text-sm text-ink-200 hover:border-accent-home"
        >
          {t("seo.ctaSecondary")}
        </Link>
      </div>
    </section>
  );
}
