"use client";
import * as React from "react";
import { expectedValue } from "@/lib/seo/calculators";

export default function EVClient() {
  const [p, setP] = React.useState("0.55");
  const [odds, setOdds] = React.useState("2.20");
  const np = Number(p);
  const no = Number(odds);
  const r = Number.isFinite(np) && Number.isFinite(no)
    ? expectedValue(np, no)
    : { error: "Inputs must be numbers." };
  return (
    <div className="space-y-3 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="block text-xs">
          <span className="mb-1 block uppercase tracking-wider text-ink-400">
            Model probability (0-1)
          </span>
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={p}
            onChange={(e) => setP(e.target.value)}
            className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
          />
        </label>
        <label className="block text-xs">
          <span className="mb-1 block uppercase tracking-wider text-ink-400">
            Decimal odds
          </span>
          <input
            type="number"
            step="0.01"
            min="1.01"
            value={odds}
            onChange={(e) => setOdds(e.target.value)}
            className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
          />
        </label>
      </div>
      {"error" in r ? (
        <p className="text-rose-300">{r.error}</p>
      ) : (
        <div className="rounded-md border border-ink-700 bg-ink-850 p-3">
          <div className="text-[10px] uppercase tracking-wider text-ink-400">
            Expected value
          </div>
          <div
            className={
              "text-2xl font-mono " +
              (r.positive ? "text-emerald-300" : "text-rose-300")
            }
          >
            {r.evPercent.toFixed(2)}%
          </div>
          <div className="text-[11px] text-ink-400">
            {r.positive ? "Positive EV" : "Negative EV"} — theoretical
            reference value only.
          </div>
        </div>
      )}
    </div>
  );
}
