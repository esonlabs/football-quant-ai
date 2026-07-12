import * as React from "react";
import type { AffiliateItem } from "@/lib/seo/affiliates";
import { AFFILIATE_DISCLAIMER } from "@/lib/seo/affiliates";
import { ExternalLink } from "lucide-react";

export function AffiliateCard({ item }: { item: AffiliateItem }) {
  return (
    <a
      href={item.url}
      target="_blank"
      rel="sponsored noopener noreferrer"
      className="group flex flex-col gap-1 rounded-xl border border-ink-700 bg-ink-900 p-4 hover:border-accent-home"
    >
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink-100 group-hover:text-accent-homeGlow">
          {item.title}
        </h3>
        <span className="rounded border border-ink-600 bg-ink-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-ink-400">
          Sponsored
        </span>
      </div>
      <p className="text-xs text-ink-400">{item.description}</p>
      <div className="mt-1 inline-flex items-center gap-1 text-xs text-accent-homeGlow">
        {item.cta}
        <ExternalLink className="h-3 w-3" />
      </div>
    </a>
  );
}

export function AffiliateList({ items }: { items: AffiliateItem[] }) {
  if (!items.length) return null;
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-4">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        Related tools and data sources
      </h3>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {items.map((it) => (
          <AffiliateCard key={it.id} item={it} />
        ))}
      </div>
      <p className="mt-3 text-[11px] text-ink-500">{AFFILIATE_DISCLAIMER}</p>
    </section>
  );
}
