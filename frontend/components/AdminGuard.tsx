"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { isAdmin, isAuthenticated } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

export function AdminGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  useEffect(() => {
    if (loading) return;
    if (!isAuthenticated(user)) {
      router.replace(`/login?next=/admin`);
    }
  }, [user, loading, router]);

  if (loading) {
    return (
      <div className={["card border-ink-700/50 bg-ink-850/40 p-6 text-ink-300", fontClass].join(" ")}>
        {t("guards.loading")}
      </div>
    );
  }
  if (!isAuthenticated(user) || !isAdmin(user)) {
    return (
      <div className="card border-rose-500/30 bg-rose-500/5 p-6 space-y-4">
        <h2 className={["font-heading text-xl font-semibold text-rose-200", fontClass].join(" ")}>
          <ShieldAlert className="inline h-5 w-5 mr-2" />
          403 · {t("guards.forbidden")}
        </h2>
        <p className={["text-sm text-ink-300", fontClass].join(" ")}>
          {t("guards.forbiddenDesc")}
        </p>
        <div className="flex gap-2">
          <Link href="/" className="btn-ghost">{t("notFound.backHome")}</Link>
        </div>
      </div>
    );
  }
  return <>{children}</>;
}
