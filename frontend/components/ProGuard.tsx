"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Lock, Sparkles } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { isAuthenticated, isPro } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

export function ProGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  useEffect(() => {
    if (loading) return;
    if (!isAuthenticated(user)) {
      router.replace(`/login?next=/backtest`);
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className={["card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300", fontClass].join(" ")}>
        <Lock className="h-4 w-4" /> {t("guards.loading")}
      </div>
    );
  }
  if (!isAuthenticated(user)) return null;
  if (!isPro(user)) {
    return (
      <div className="card border-amber-500/30 bg-amber-500/5 p-6 space-y-4">
        <h2 className={["font-heading text-xl font-semibold text-amber-200", fontClass].join(" ")}>
          <Lock className="inline h-5 w-5 mr-2" />
          {t("guards.proRequired")}
        </h2>
        <p className={["text-sm text-ink-300", fontClass].join(" ")}>
          {t("guards.proRequiredDesc")}
        </p>
        <div className="flex flex-wrap gap-2">
          <Link href="/pricing" className="btn-primary">
            <Sparkles className="h-4 w-4" /> {t("guards.proCta")}
          </Link>
        </div>
      </div>
    );
  }
  return <>{children}</>;
}
