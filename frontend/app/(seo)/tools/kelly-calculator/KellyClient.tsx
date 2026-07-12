"use client";
import * as React from "react";
import { kelly } from "@/lib/seo/calculators";

export default function KellyClient() {
  const [p, setP] = React.useState("0.55");
  const [odds, setOdds] = React.useState("2.20");
  const [frac, setFrac] = React.useState("0.25");
  const [cap, setCap] = React.useState("0.10");
  const np = Number(p);
  const no = Number(odds);
  const nf = Number(frac);
  const nc = Number(cap);
  const r =
    Number.isFinite(np) && Number.isFinite(no) && Number.isFinite(nf) && Number.isFinite(nc)
      ? kelly(np, no, nf, nc)
      : { error: "Inputs must be numbers." };
  return (
    <div className="space-y-3 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <NumField label="Probability (0-1)" value={p} onChange={setP} />
        <NumField label="Decimal odds" value={odds} onChange={setOdds} min="1.01" />
        <NumField label="Fractional Kelly (0-1)" value={frac} onChange={setFrac} min="0.01" max="1" />
        <NumField label="Max exposure (0-1)" value={cap} onChange={setCap} min="0.01" max="1" />
      </div>
      {"error" in r ? (
        <p className="text-rose-300">{r.error}</p>
      ) : (
        <div className="rounded-md border border-ink-700 bg-ink-850 p-3 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Raw Kelly</div>
              <div className="font-mono text-lg text-ink-100">
                {(r.rawKelly * 100).toFixed(2)}%
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Fractional Kelly</div>
              <div className="font-mono text-lg text-ink-100">
                {(r.fractionalKelly * 100).toFixed(2)}%
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Capped exposure</div>
              <div className="font-mono text-lg text-ink-100">
                {(r.capped * 100).toFixed(2)}%
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Risk level</div>
              <div className="font-mono text-lg text-ink-100 uppercase">{r.riskLevel}</div>
            </div>
          </div>
          <div className="mt-2 text-[11px] text-ink-400">
            Kelly output is only a theoretical exposure reference, not an
            action recommendation. The model probability is still your
            responsibility.
          </div>
        </div>
      )}
    </div>
  );
}

function NumField({
  label,
  value,
  onChange,
  min,
  max,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  min?: string;
  max?: string;
}) {
  return (
    <label className="block text-xs">
      <span className="mb-1 block uppercase tracking-wider text-ink-400">{label}</span>
      <input
        type="number"
        step="0.01"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
      />
    </label>
  );
}
