"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  Calculator,
  Database,
  FileText,
  FlaskConical,
  Globe2,
  Home as HomeIcon,
  LineChart,
  PlugZap,
  Settings,
  Sparkles,
  Trophy,
  Wallet,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { isAdmin } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";
import { UserMenu } from "./UserMenu";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { BrandMark } from "./BrandMark";

export function Navbar() {
  const pathname = usePathname() || "/";
  const { user } = useAuth();
  const isAdminUser = isAdmin(user);
  const { t } = useLanguage();

  const PRIMARY_NAV = [
    { href: "/", label: t("nav.home"), icon: HomeIcon },
    { href: "/predict", label: t("nav.predict"), icon: LineChart },
    { href: "/odds", label: t("nav.odds"), icon: Wallet },
    { href: "/backtest", label: t("nav.backtest"), icon: FlaskConical },
    { href: "/coverage", label: t("nav.coverage"), icon: Database },
  ] as const;

  const SEO_NAV = [
    { href: "/world-cup", label: t("nav.worldCup"), icon: Trophy },
    { href: "/leagues", label: t("nav.leagues"), icon: Globe2 },
    { href: "/teams", label: t("nav.teams"), icon: Database },
    { href: "/tools", label: t("nav.tools"), icon: Calculator },
    { href: "/tools/football-glossary", label: t("nav.glossary"), icon: BookOpen },
    { href: "/guides", label: t("nav.guides"), icon: FileText },
    { href: "/pricing", label: t("nav.pricing"), icon: Sparkles },
  ] as const;

  const ACCOUNT_NAV = [
    { href: "/account", label: t("nav.account"), icon: Settings },
    { href: "/enrichment", label: t("nav.enrichment"), icon: PlugZap },
  ] as const;

  const ADMIN_NAV = [
    { href: "/admin", label: t("nav.admin"), icon: Settings },
  ] as const;

  function isActive(href: string): boolean {
    if (href === "/") return pathname === "/";
    if (href === "/tools")
      return pathname === "/tools" || (pathname.startsWith("/tools/") && !pathname.startsWith("/tools/football-glossary"));
    if (href === "/tools/football-glossary")
      return pathname.startsWith("/tools/football-glossary");
    return pathname === href || pathname.startsWith(href + "/");
  }

  return (
    <header className="sticky top-0 z-50 border-b border-white/8 bg-ink-950/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link
          href="/"
          className="group transition-all duration-200 hover:opacity-100"
          aria-label="Football Quant AI Home"
        >
          <BrandMark size="md" />
        </Link>

        <nav className="flex flex-1 flex-wrap items-center justify-end gap-1">
          {[...PRIMARY_NAV, ...SEO_NAV].map((item) => {
            const active = isActive(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={[
                  "relative inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-all duration-200",
                  active
                    ? "bg-brand/12 text-brand border border-brand/35 shadow-glow-lax"
                    : "text-ink-300 hover:text-ink-50 hover:bg-white/5 border border-transparent",
                ].join(" ")}
              >
                <Icon className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{item.label}</span>
              </Link>
            );
          })}
          {user
            ? ACCOUNT_NAV.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={[
                      "relative inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-all duration-200",
                      active
                        ? "bg-ink-800 text-ink-50 border border-white/15"
                        : "text-ink-400 hover:text-ink-50 hover:bg-white/5 border border-transparent",
                    ].join(" ")}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">{item.label}</span>
                  </Link>
                );
              })
            : null}
          {isAdminUser
            ? ADMIN_NAV.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="relative inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 px-2.5 py-1.5 text-xs font-semibold text-rose-300 hover:text-rose-200 hover:bg-rose-500/10"
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">{item.label}</span>
                  </Link>
                );
              })
            : null}
          <LanguageSwitcher compact />
          <UserMenu />
        </nav>
      </div>
    </header>
  );
}
