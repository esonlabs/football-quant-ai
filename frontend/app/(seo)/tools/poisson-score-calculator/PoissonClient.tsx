"use client";
import * as React from "react";
import { poissonScoreMatrix } from "@/lib/seo/calculators";

export default function PoissonClient() {
  const [h, setH] = React.useState("1.55");
  const [a, setA] = React.useState("1.05");
  const nh = Number(h);
  const na = Number(a);
  const r =
    Number.isFinite(nh) && Number.isFinite(na)
      ? poissonScoreMatrix(nh, na, 6)
      : { error: "Inputs must be numbers." };
  return (
    <div className="space-y-3 text-sm text-ink-200">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label="Home expected goals" value={h} onChange={setH} />
        <Field label="Away expected goals" value={a} onChange={setA} />
      </div>
      {"error" in r ? (
        <p className="text-rose-300">{r.error}</p>
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-3 gap-3 text-center text-sm">
            <Stat label="Home win" value={r.homeWin * 100} suffix="%" />
            <Stat label="Draw" value={r.draw * 100} suffix="%" />
            <Stat label="Away win" value={r.awayWin * 100} suffix="%" />
          </div>
          <div>
            <div className="mb-1 text-[10px] uppercase tracking-wider text-ink-400">
              Top 5 most likely scorelines
            </div>
            <ol className="space-y-1 text-sm text-ink-200">
              {r.top5.map((s) => (
                <li
                  key={s.score}
                  className="flex items-center justify-between rounded border border-ink-700 bg-ink-850 px-2 py-1"
                >
                  <span className="font-mono">{s.score}</span>
                  <span className="text-xs text-ink-300">
                    {(s.prob * 100).toFixed(2)}%
                  </span>
                </li>
              ))}
            </ol>
          </div>
          <div>
            <div className="mb-1 text-[10px] uppercase tracking-wider text-ink-400">
              Score matrix (0-0 to 6-6)
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-center text-xs">
                <thead>
                  <tr className="text-ink-400">
                    <th></th>
                    {Array.from({ length: 7 }, (_, i) => (
                      <th key={i} className="px-1">{i}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {r.matrix.map((row, hi) => (
                    <tr key={hi}>
                      <th className="px-1 text-ink-400">{hi}</th>
                      {row.map((p, ai) => (
                        <td
                          key={ai}
                          className={
                            "px-1 py-1 " +
                            (p > 0.1
                              ? "bg-accent-home/30"
                              : p > 0.05
                                ? "bg-accent-home/15"
                                : p > 0.02
                                  ? "bg-ink-700"
                                  : "bg-ink-850")
                          }
                        >
                          {(p * 100).toFixed(1)}%
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  suffix,
}: {
  label: string;
  value: number;
  suffix: string;
}) {
  return (
    <div className="rounded-md border border-ink-700 bg-ink-850 p-2">
      <div className="text-[10px] uppercase tracking-wider text-ink-400">{label}</div>
      <div className="text-lg font-mono text-ink-100">
        {value.toFixed(1)}
        {suffix}
      </div>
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
        step="0.05"
        min="0"
        max="6"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-100"
      />
    </label>
  );
}
