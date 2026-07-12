"use client";

import { useState } from "react";
import { Check, Crown, Sparkles } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { isAuthenticated } from "@/lib/auth";
import { createCheckout } from "@/lib/api";
import type { PlanPublic } from "@/lib/types";
import { useLanguage } from "@/lib/i18n";

export function PricingCard({ plan }: { plan: PlanPublic }) {
  const { user } = useAuth();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  const onUpgrade = async () => {
    if (!isAuthenticated(user)) {
      window.location.href = `/login?next=/pricing`;
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const r = await createCheckout(plan.plan_code);
      if (!r.configured) {
        setError(r.note || r.error || t("pricingPage.notConfigured"));
        return;
      }
      if (r.checkout_url) {
        window.location.href = r.checkout_url;
      } else {
        setError(t("pricingPage.noCheckoutUrl"));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : t("pricingPage.checkoutInitFailed"));
    } finally {
      setSubmitting(false);
    }
  };

  const isFree = plan.plan_code === "free";
  const isCurrent = plan.is_current;

  const ctaLabel = isCurrent
    ? t("pricing.currentPlan")
    : isFree
      ? t("pricing.free")
      : submitting
        ? t("common.loading")
        : t("pricing.upgrade");

  const subtitle = isFree
    ? t("pricingPage.freeSubtitle")
    : plan.plan_code === "pro_yearly"
      ? t("pricingPage.yearlySubtitle")
      : t("pricingPage.monthlySubtitle");

  return (
    <div
      className={[
        "card relative p-6 space-y-4 border-ink-700/50 bg-ink-850/60 transition-all",
        isCurrent ? "ring-1 ring-emerald-500/40" : "",
        plan.plan_code === "pro_yearly" ? "shadow-[0_0_25px_rgba(99,102,241,0.18)]" : "",
      ].join(" ")}
    >
      {plan.plan_code === "pro_yearly" ? (
        <span className="absolute -top-3 right-4 inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-indigo-600 to-fuchsia-600 text-white px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider">
          <Sparkles className="h-3 w-3" /> {t("pricingPage.saveBadge")}
        </span>
      ) : null}

      <header>
        <h3 className="font-heading text-lg font-bold text-ink-100">{plan.name}</h3>
        <p className={["text-xs text-ink-400 mt-1", fontClass].join(" ")}>
          {subtitle}
        </p>
      </header>

      <div className="space-y-1">
        <div className="flex items-baseline gap-1">
          <span className="text-3xl font-extrabold text-ink-100">
            {plan.price_monthly > 0 ? `$${plan.price_monthly.toFixed(0)}` : t("pricingPage.freeLabel")}
          </span>
          {plan.price_monthly > 0 ? (
            <span className="text-xs text-ink-400">{t("pricing.perMonth")}</span>
          ) : null}
        </div>
        {plan.plan_code === "pro_yearly" ? (
          <p className="text-xs text-ink-400">${plan.price_yearly.toFixed(0)} {t("pricing.perYear")}</p>
        ) : null}
      </div>

      <ul className="text-xs text-ink-300 space-y-1.5">
        {plan.features.map((f) => (
          <li key={f} className="flex items-start gap-1.5">
            <Check className="h-3.5 w-3.5 text-emerald-400 mt-0.5" />
            <span>{f}</span>
          </li>
        ))}
      </ul>

      <button
        type="button"
        onClick={onUpgrade}
        disabled={submitting || isCurrent || isFree}
        className={[
          "w-full inline-flex items-center justify-center gap-1.5 rounded-lg px-4 py-2 text-sm font-semibold transition-all",
          isCurrent
            ? "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 cursor-default"
            : isFree
            ? "bg-ink-800/60 text-ink-400 border border-ink-700/40 cursor-default"
            : "bg-gradient-to-r from-indigo-600 to-fuchsia-600 text-white hover:opacity-95 shadow-[0_0_15px_rgba(99,102,241,0.3)]",
        ].join(" ")}
      >
        <Crown className="h-4 w-4" />
        {ctaLabel}
      </button>
      {error ? <p className="text-xs text-rose-300">{error}</p> : null}
    </div>
  );
}
