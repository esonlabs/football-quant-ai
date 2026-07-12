"use client";
import * as React from "react";
import { impliedProbability } from "@/lib/seo/calculators";

export default function ImpliedProbabilityPage() {
  const [home, setHome] = React.useState("2.10");
  const [draw, setDraw] = React.useState("3.40");
  const [away, setAway] = React.useState("3.60");
  const numHome = Number(home);
  const numDraw = Number(draw);
  const numAway = Number(away);
  const result = React.useMemo(
    () =>
      Number.isFinite(numHome) &&
      Number.isFinite(numDraw) &&
      Number.isFinite(numAway)
        ? impliedProbability(numHome, numDraw, numAway)
        : { error: "Odds must be numbers." },
    [numHome, numDraw, numAway],
  );
  return (
    <div className="space-y-4 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Field
          label="Home odds"
          value={home}
          onChange={setHome}
        />
        <Field label="Draw odds" value={draw} onChange={setDraw} />
        <Field label="Away odds" value={away} onChange={setAway} />
      </div>
      {"error" in result ? (
        <p className="text-rose-300">{result.error}</p>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Block label="Raw implied (Home / Draw / Away)">
            <div className="space-y-0.5">
              {result.raw.map((r, idx) => (
                <div key={idx} className="flex justify-between">
                  <span>{["Home", "Draw", "Away"][idx]}</span>
                  <span className="font-mono">{(r * 100).toFixed(2)}%</span>
                </div>
              ))}
            </div>
          </Block>
          <Block label="Normalised probability">
            <div className="space-y-0.5">
              {result.normalised.map((r, idx) => (
                <div key={idx} className="flex justify-between">
                  <span>{["Home", "Draw", "Away"][idx]}</span>
                  <span className="font-mono">{(r * 100).toFixed(2)}%</span>
                </div>
              ))}
            </div>
          </Block>
          <Block label="Market margin (overround)">
            <div className="font-mono text-lg text-ink-100">
              {(result.overround * 100).toFixed(2)}%
            </div>
            <div className="text-[11px] text-ink-400">
              sum of raw implied = {result.sum.toFixed(4)}
            </div>
          </Block>
        </div>
      )}
    </div>
  );
}

function Field({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <label className="block text-xs">
      <span className="mb-1 block uppercase tracking-wider text-ink-400">
        {label}
      </span>
      <input
        type="number"
        step="0.01"
        min="1.01"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
      />
    </label>
  );
}

function Block({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-md border border-ink-700 bg-ink-850 p-3">
      <div className="mb-1 text-[10px] uppercase tracking-wider text-ink-400">
        {label}
      </div>
      {children}
    </div>
  );
}
