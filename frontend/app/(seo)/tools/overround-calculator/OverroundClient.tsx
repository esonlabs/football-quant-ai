"use client";
import * as React from "react";
import { impliedProbability } from "@/lib/seo/calculators";

export default function OverroundClient() {
  const [home, setHome] = React.useState("1.95");
  const [draw, setDraw] = React.useState("3.50");
  const [away, setAway] = React.useState("4.00");
  const num = [Number(home), Number(draw), Number(away)];
  const result = num.every(Number.isFinite)
    ? impliedProbability(num[0], num[1], num[2])
    : { error: "Odds must be numbers." };
  return (
    <div className="space-y-3 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          { label: "Home", val: home, set: setHome },
          { label: "Draw", val: draw, set: setDraw },
          { label: "Away", val: away, set: setAway },
        ].map((f) => (
          <label key={f.label} className="block text-xs">
            <span className="mb-1 block uppercase tracking-wider text-ink-400">
              {f.label} odds
            </span>
            <input
              type="number"
              step="0.01"
              min="1.01"
              value={f.val}
              onChange={(e) => f.set(e.target.value)}
              className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
            />
          </label>
        ))}
      </div>
      {"error" in result ? (
        <p className="text-rose-300">{result.error}</p>
      ) : (
        <div className="rounded-md border border-ink-700 bg-ink-850 p-3">
          <div className="text-[10px] uppercase tracking-wider text-ink-400">
            Market margin
          </div>
          <div className="text-2xl font-mono text-ink-100">
            {(result.overround * 100).toFixed(2)}%
          </div>
          <div className="text-[11px] text-ink-400">
            Raw implied sum: {result.sum.toFixed(4)}
          </div>
          <div className="mt-2 text-[11px] text-ink-400">
            {result.overround < 0.04
              ? "Low margin — market is competitive."
              : result.overround < 0.08
                ? "Typical margin for major leagues."
                : "Elevated margin — model probabilities will diverge from bookmaker prices more strongly."}
          </div>
        </div>
      )}
    </div>
  );
}
