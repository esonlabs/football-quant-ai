"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { CreditCard, LogIn, LogOut, User as UserIcon, ShieldCheck, Crown } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { isAdmin, isAuthenticated, isPro, isRealUser } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

export function UserMenu() {
  const { user, signOut } = useAuth();
  const pathname = usePathname() || "/";
  const { t } = useLanguage();

  if (!isRealUser(user)) {
    const next = encodeURIComponent(pathname);
    return (
      <Link
        href={`/login?next=${next}`}
        className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold tracking-wide text-ink-200 hover:bg-ink-800/40 border border-ink-700/40 transition-all"
      >
        <LogIn className="h-3.5 w-3.5" /> {t("nav.login")}
      </Link>
    );
  }

  const accountLabel = user?.name || user?.email || t("account.title");

  return (
    <div className="flex items-center gap-2">
      {isPro(user) ? (
        <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/10 border border-amber-500/30 text-amber-300 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider">
          <Crown className="h-3 w-3" /> Pro
        </span>
      ) : null}
      {isAdmin(user) ? (
        <span className="inline-flex items-center gap-1 rounded-md bg-rose-500/10 border border-rose-500/30 text-rose-300 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider">
          <ShieldCheck className="h-3 w-3" /> Admin
        </span>
      ) : null}
      <Link
        href="/account"
        className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold text-ink-200 hover:bg-ink-800/40 border border-ink-700/40"
      >
        <UserIcon className="h-3.5 w-3.5" />
        <span className="max-w-[120px] truncate">{accountLabel}</span>
      </Link>
      {!isPro(user) ? (
        <Link
          href="/pricing"
          className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-3 py-2 text-xs font-semibold text-white shadow-[0_0_10px_rgba(99,102,241,0.4)]"
        >
          <CreditCard className="h-3.5 w-3.5" /> {t("pricing.upgrade")} Pro
        </Link>
      ) : null}
      <button
        onClick={signOut}
        type="button"
        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs text-ink-400 hover:text-rose-300 hover:bg-ink-800/40 border border-transparent"
        aria-label={t("nav.logout")}
      >
        <LogOut className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
