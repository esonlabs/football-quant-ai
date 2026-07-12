import * as React from "react";

export function DataFreshnessBadge({
  updatedAt,
  source,
}: {
  updatedAt?: string | null;
  source?: string | null;
}) {
  if (!updatedAt && !source) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-ink-700 bg-ink-850 px-2 py-0.5 text-[11px] text-ink-300">
      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
      {source ? `Source: ${source}` : "Data source"}
      {updatedAt ? ` · updated ${updatedAt}` : ""}
    </span>
  );
}
