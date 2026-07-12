"use client";
import * as React from "react";

export interface TOCItem {
  id: string;
  label: string;
}

export function TableOfContents({ items }: { items: TOCItem[] }) {
  if (!items.length) return null;
  return (
    <nav
      aria-label="Table of contents"
      className="rounded-xl border border-ink-700 bg-ink-900 p-4 text-sm"
    >
      <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-400">
        On this page
      </h2>
      <ul className="space-y-1">
        {items.map((it) => (
          <li key={it.id}>
            <a
              href={`#${it.id}`}
              className="text-ink-300 hover:text-ink-100"
            >
              {it.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
