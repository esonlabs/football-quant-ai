"use client";
import Link from "next/link";
import * as React from "react";
import { ChevronRight } from "lucide-react";
import { useLanguage } from "@/lib/i18n";

export interface CrumbItem {
  label: string;
  href?: string;
}

export function Breadcrumbs({ items }: { items: CrumbItem[] }) {
  const { t } = useLanguage();
  return (
    <nav aria-label={t("seo.breadcrumb")} className="text-xs text-ink-400">
      <ol className="flex flex-wrap items-center gap-1">
        {items.map((it, idx) => {
          const last = idx === items.length - 1;
          return (
            <li key={`${it.label}-${idx}`} className="flex items-center gap-1">
              {it.href && !last ? (
                <Link
                  href={it.href}
                  className="hover:text-ink-200 underline-offset-2 hover:underline"
                >
                  {it.label}
                </Link>
              ) : (
                <span className={last ? "text-ink-200" : ""}>{it.label}</span>
              )}
              {!last && <ChevronRight className="h-3 w-3 opacity-60" />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
