import Link from "next/link";
import * as React from "react";

export interface InternalLinkGridItem {
  label: string;
  href: string;
}

export function InternalLinkGrid({
  title,
  items,
}: {
  title: string;
  items: InternalLinkGridItem[];
}) {
  if (!items.length) return null;
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        {title}
      </h3>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
        {items.map((it) => (
          <Link
            key={it.href}
            href={it.href}
            className="rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-xs text-ink-300 hover:text-ink-100"
          >
            {it.label}
          </Link>
        ))}
      </div>
    </section>
  );
}
