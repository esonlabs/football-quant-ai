"use client";
import * as React from "react";
import { eloExpected } from "@/lib/seo/calculators";

export default function EloClient() {
  const [h, setH] = React.useState("1600");
  const [a, setA] = React.useState("1500");
  const [adv, setAdv] = React.useState("100");
  const nh = Number(h);
  const na = Number(a);
  const nad = Number(adv);
  const r =
    Number.isFinite(nh) && Number.isFinite(na) && Number.isFinite(nad)
      ? eloExpected(nh, na, nad)
      : { error: "Inputs must be numbers." };
  return (
    <div className="space-y-3 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Field label="Home Elo" value={h} onChange={setH} />
        <Field label="Away Elo" value={a} onChange={setA} />
        <Field label="Home advantage" value={adv} onChange={setAdv} />
      </div>
      {"error" in r ? (
        <p className="text-rose-300">{r.error}</p>
      ) : (
        <div className="rounded-md border border-ink-700 bg-ink-850 p-3">
          <div className="text-[10px] uppercase tracking-wider text-ink-400">
            Expected score
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Home</div>
              <div className="font-mono text-xl text-ink-100">
                {(r.expectedHome * 100).toFixed(1)}%
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-ink-400">Away</div>
              <div className="font-mono text-xl text-ink-100">
                {(r.expectedAway * 100).toFixed(1)}%
              </div>
            </div>
          </div>
          <div className="mt-2 text-[11px] text-ink-400">
            Adjusted home rating = home Elo + home advantage = {nh + nad}. Rating
            diff vs away = {r.ratingDiff.toFixed(0)}.
          </div>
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
      <span className="mb-1 block uppercase tracking-wider text-ink-400">{label}</span>
      <input
        type="number"
        step="1"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
      />
    </label>
  );
}
