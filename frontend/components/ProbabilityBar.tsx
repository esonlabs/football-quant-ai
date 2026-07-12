/**
 * Horizontal probability bar for three-way outcomes.
 *
 * Colors are intentionally distinct and stable: home win = blue,
 * draw = amber, away win = red. We do NOT use a "good/bad" green/red
 * colour scheme; this is a probability visualisation, not a status.
 */

export interface ProbabilityBarItem {
  label: string;
  value: number; // 0..1
  color: "home" | "draw" | "away";
  side: "home" | "away"; // which side this row belongs to
}

const COLOR_CLASS: Record<ProbabilityBarItem["color"], string> = {
  home: "bg-gradient-to-r from-indigo-600 via-accent-home to-accent-homeGlow shadow-[0_0_10px_rgba(79,70,229,0.5)]",
  draw: "bg-gradient-to-r from-amber-600 via-accent-draw to-accent-drawGlow shadow-[0_0_10px_rgba(217,119,6,0.5)]",
  away: "bg-gradient-to-r from-rose-600 via-accent-away to-accent-awayGlow shadow-[0_0_10px_rgba(225,29,72,0.5)]",
};

const TEXT_CLASS: Record<ProbabilityBarItem["color"], string> = {
  home: "text-accent-homeGlow",
  draw: "text-accent-drawGlow",
  away: "text-accent-awayGlow",
};

function pct(v: number): string {
  if (!Number.isFinite(v)) return "—";
  return `${(v * 100).toFixed(1)}%`;
}

export function ProbabilityBar({ items }: { items: ProbabilityBarItem[] }) {
  return (
    <div className="space-y-4">
      {items.map((it) => {
        const v = Math.max(0, Math.min(1, it.value || 0));
        return (
          <div key={it.label} className="p-3.5 rounded-xl border border-ink-700/40 bg-ink-950/20 hover:bg-ink-900/30 transition-all duration-200">
            <div className="mb-2 flex items-center justify-between text-xs font-bold tracking-wide">
              <span className="text-ink-200">{it.label}</span>
              <span className={`font-mono text-sm tabular-nums font-black ${TEXT_CLASS[it.color]}`}>
                {pct(v)}
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-ink-950 border border-ink-700/30">
              <div
                className={`h-full ${COLOR_CLASS[it.color]} transition-all duration-500 rounded-full`}
                style={{ width: `${v * 100}%` }}
                aria-label={`${it.label} ${pct(v)}`}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
