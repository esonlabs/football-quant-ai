import Link from "next/link";
import * as React from "react";

export interface RelatedLink {
  label: string;
  href: string;
  hint?: string;
}

export function RelatedLinks({
  title,
  links,
  locale = "en",
}: {
  title?: string;
  links: RelatedLink[];
  locale?: "zh" | "en";
}) {
  if (!links.length) return null;
  const displayTitle = title || (locale === "zh" ? "相关页面" : "Related pages");
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-300">
        {displayTitle}
      </h2>
      <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {links.map((l) => (
          <li key={l.href}>
            <Link
              href={l.href}
              className="block rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-200 hover:border-accent-home hover:text-accent-homeGlow"
            >
              <div className="font-medium">{l.label}</div>
              {l.hint && (
                <div className="text-xs text-ink-400">{l.hint}</div>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
