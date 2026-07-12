import * as React from "react";

export interface FAQItem {
  q: string;
  a: string;
}

export function FAQSection({ items, locale = "en" }: { items: FAQItem[]; locale?: "zh" | "en" }) {
  if (!items.length) return null;
  return (
    <section className="rounded-xl border border-ink-700 bg-ink-900 p-5">
      <h2 className="mb-3 text-base font-semibold text-ink-100">
        {locale === "zh" ? "常见问题" : "Frequently asked questions"}
      </h2>
      <div className="space-y-3">
        {items.map((it, idx) => (
          <details
            key={idx}
            className="rounded-md border border-ink-700 bg-ink-850 p-3"
          >
            <summary className="cursor-pointer text-sm font-medium text-ink-200">
              {it.q}
            </summary>
            <p className="mt-2 text-sm leading-relaxed text-ink-300">{it.a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
