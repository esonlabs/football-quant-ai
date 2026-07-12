import type { ReactNode } from "react";

/**
 * Compact KPI card. Use on the home page and across the dashboard.
 * FIFA-26 inspired: chunky display number, glow on hover.
 */
export function StatCard({
  title,
  value,
  hint,
  icon,
  accent = "default",
}: {
  title: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  accent?: "default" | "home" | "draw" | "away" | "good" | "warn" | "bad" | "lax" | "mia" | "mex";
}) {
  const accentClass: Record<string, string> = {
    default: "text-ink-50",
    home:    "text-accent-homeGlow",
    draw:    "text-accent-drawGlow",
    away:    "text-accent-awayGlow",
    good:    "text-good",
    warn:    "text-warn",
    bad:     "text-bad",
    lax:     "text-c26-lax",
    mia:     "text-c26-mia",
    mex:     "text-c26-mex",
  };

  const hoverBorderClass: Record<string, string> = {
    default: "hover:border-white/20",
    home:    "hover:border-accent-home/45 hover:shadow-glow-home",
    draw:    "hover:border-accent-draw/45 hover:shadow-glow-draw",
    away:    "hover:border-accent-away/45 hover:shadow-glow-away",
    good:    "hover:border-good/45 hover:shadow-glow-good",
    warn:    "hover:border-warn/45 hover:shadow-glow-warn",
    bad:     "hover:border-bad/45 hover:shadow-glow-bad",
    lax:     "hover:border-c26-lax/55 hover:shadow-glow-lax",
    mia:     "hover:border-c26-mia/55 hover:shadow-glow-mia",
    mex:     "hover:border-c26-mex/55 hover:shadow-glow-mex",
  };

  const iconColor: Record<string, string> = {
    default: "text-ink-400",
    home:    "text-accent-homeGlow",
    draw:    "text-accent-drawGlow",
    away:    "text-accent-awayGlow",
    good:    "text-good",
    warn:    "text-warn",
    bad:     "text-bad",
    lax:     "text-c26-lax",
    mia:     "text-c26-mia",
    mex:     "text-c26-mex",
  };

  return (
    <div
      className={[
        "card p-5 border-white/8 transition-all duration-300",
        hoverBorderClass[accent],
      ].join(" ")}
    >
      <div className="flex items-start justify-between gap-2 border-b border-white/6 pb-2 mb-2">
        <p className="label text-ink-400">{title}</p>
        {icon ? <div className={[iconColor[accent], "transition-colors duration-200"].join(" ")}>{icon}</div> : null}
      </div>
      <p className={["text-2xl font-black font-heading tracking-tight stat-num", accentClass[accent]].join(" ")}>
        {value}
      </p>
      {hint ? (
        <p className="mt-1.5 text-xs text-ink-400 font-medium">{hint}</p>
      ) : null}
    </div>
  );
}
