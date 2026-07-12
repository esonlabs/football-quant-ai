"use client";

/**
 * 近期状态卡片（Form Trend）
 * 把 W / D / L 翻译成 胜 / 平 / 负，
 * 同时给主客两队近 5 / 10 场提供可视化。
 */

import type { FeatureSummary } from "@/lib/types";

function translate(seq: string | null | undefined): { items: string[]; raw: string } {
  if (!seq) return { items: [], raw: "—" };
  const parts = seq.split("-").filter(Boolean);
  const items = parts.map((p) => (p === "W" ? "胜" : p === "D" ? "平" : p === "L" ? "负" : p));
  return { items, raw: seq };
}

function colorFor(p: string): string {
  if (p === "胜") return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
  if (p === "平") return "bg-amber-500/15 text-amber-400 border-amber-500/30";
  if (p === "负") return "bg-rose-500/15 text-rose-400 border-rose-500/30";
  return "bg-ink-800/40 text-ink-300 border-ink-700/30";
}

export function FormTrendCard({
  summary,
  homeTeam,
  awayTeam,
  homeFormLong,
  awayFormLong,
  homeHomeForm,
  awayAwayForm,
}: {
  summary: FeatureSummary | null | undefined;
  homeTeam: string;
  awayTeam: string;
  homeFormLong?: string | null;
  awayFormLong?: string | null;
  homeHomeForm?: string | null;
  awayAwayForm?: string | null;
}) {
  const home5 = translate(summary?.home_last_5_form ?? homeFormLong ?? null);
  const away5 = translate(summary?.away_last_5_form ?? awayFormLong ?? null);
  const home10 = translate(homeFormLong ?? null);
  const away10 = translate(awayFormLong ?? null);
  const homeHome = translate(homeHomeForm ?? null);
  const awayAway = translate(awayAwayForm ?? null);

  return (
    <div className="card p-5 border-ink-700/50 shadow-md">
      <h3 className="mb-4 font-heading text-xs font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/30 pb-2">
        近期状态序列
      </h3>
      <FormRow label={`主队 ${homeTeam} · 近 5 场`} seq={home5} />
      <FormRow label={`客队 ${awayTeam} · 近 5 场`} seq={away5} />
      {home10.raw !== "—" ? <FormRow label={`主队 · 近 10 场`} seq={home10} /> : null}
      {away10.raw !== "—" ? <FormRow label={`客队 · 近 10 场`} seq={away10} /> : null}
      {homeHome.raw !== "—" ? <FormRow label={`主队 · 近 5 个主场`} seq={homeHome} /> : null}
      {awayAway.raw !== "—" ? <FormRow label={`客队 · 近 5 个客场`} seq={awayAway} /> : null}
    </div>
  );
}

function FormRow({ label, seq }: { label: string; seq: { items: string[]; raw: string } }) {
  return (
    <div className="mb-3 last:mb-0">
      <p className="text-[11px] text-ink-400 mb-1.5 font-medium">{label}</p>
      {seq.items.length === 0 ? (
        <p className="text-xs text-ink-600">—</p>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {seq.items.map((p, i) => (
            <span
              key={i}
              className={`inline-flex h-7 min-w-[28px] items-center justify-center rounded-md border px-2 text-xs font-bold ${colorFor(p)}`}
            >
              {p}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
