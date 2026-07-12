"use client";

import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth-context";
import { isAuthenticated } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  useEffect(() => {
    if (loading) return;
    if (!isAuthenticated(user)) {
      const cur = typeof window !== "undefined" ? window.location.pathname + window.location.search : "/";
      router.replace(`/login?next=${encodeURIComponent(cur)}`);
    }
  }, [user, loading, router]);

  if (loading || !isAuthenticated(user)) {
    return (
      <div className={["card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300", fontClass].join(" ")}>
        <Loader2 className="h-4 w-4 animate-spin" /> {t("common.loading")}
      </div>
    );
  }
  return <>{children}</>;
}
