"use client";

/**
 * BrandMark
 *
 * A "26-style" geometric brand identity for Football Quant AI.
 * It does NOT copy FIFA's official logo. Instead it borrows the design
 * language: bold geometric numerals, block colors, host-city palette
 * accents, and tight composition. The "26" here is metaphorical for
 * "football data, two halves: research + application".
 *
 * Variants:
 *   - "full"   : stacked badge with wordmark (for hero, navbar)
 *   - "mark"   : square badge only (for favicon-style usage)
 *   - "inline" : mark + wordmark in a row (for compact nav)
 */
type Variant = "full" | "mark" | "inline";
type Size = "sm" | "md" | "lg" | "xl";

const sizeMap: Record<Size, { markBox: string; markText: string; titleText: string; subText: string }> = {
  sm: { markBox: "h-8 w-8",   markText: "text-[11px]",  titleText: "text-sm",    subText: "text-[9px]" },
  md: { markBox: "h-10 w-10", markText: "text-[14px]",  titleText: "text-base",  subText: "text-[10px]" },
  lg: { markBox: "h-14 w-14", markText: "text-[20px]",  titleText: "text-lg",    subText: "text-[11px]" },
  xl: { markBox: "h-20 w-20", markText: "text-[30px]",  titleText: "text-2xl",   subText: "text-xs" },
};

export function BrandMark({
  variant = "inline",
  size = "md",
  withSubtitle = true,
  className = "",
}: {
  variant?: Variant;
  size?: Size;
  withSubtitle?: boolean;
  className?: string;
}) {
  const s = sizeMap[size];

  const Mark = (
    <div
      className={[
        s.markBox,
        "relative grid place-items-center rounded-xl overflow-hidden",
        "bg-ink-950 ring-1 ring-white/10",
        "shadow-[0_0_22px_rgba(255,196,0,0.18)]",
        "transition-transform duration-300 group-hover:scale-[1.04]",
      ].join(" ")}
      aria-hidden
    >
      <svg viewBox="0 0 64 64" className="h-full w-full" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="logo-g-bar1" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#E5095F" />
            <stop offset="100%" stopColor="#FF7A1A" />
          </linearGradient>
          <linearGradient id="logo-g-bar2" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#15D6C8" />
            <stop offset="100%" stopColor="#1A5BFF" />
          </linearGradient>
          <linearGradient id="logo-g-bar3" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor="#7BFF1F" />
            <stop offset="100%" stopColor="#FFC400" />
          </linearGradient>
          <linearGradient id="logo-g-trend" x1="0" y1="1" x2="1" y2="0">
            <stop offset="0%" stopColor="#FFC400" />
            <stop offset="100%" stopColor="#FFDD66" />
          </linearGradient>
          <filter id="logo-glow" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feComposite in="SourceGraphic" in2="blur" operator="over" />
          </filter>
        </defs>

        {/* Soccer Ball mesh background */}
        <g opacity="0.25">
          <circle cx="32" cy="32" r="26" stroke="#FFFFFF" strokeWidth="1.5" />
          <polygon points="32,22 41,28.5 37.6,39 26.4,39 23,28.5" stroke="#FFFFFF" strokeWidth="1.2" fill="rgba(255,255,255,0.02)" />
          <line x1="32" y1="22" x2="32" y2="6" stroke="#FFFFFF" strokeWidth="1.2" />
          <line x1="41" y1="28.5" x2="56.5" y2="23.5" stroke="#FFFFFF" strokeWidth="1.2" />
          <line x1="37.6" y1="39" x2="47.3" y2="54.2" stroke="#FFFFFF" strokeWidth="1.2" />
          <line x1="26.4" y1="39" x2="16.7" y2="54.2" stroke="#FFFFFF" strokeWidth="1.2" />
          <line x1="23" y1="28.5" x2="7.5" y2="23.5" stroke="#FFFFFF" strokeWidth="1.2" />
          <polygon points="32,6 56.5,23.5 47.3,54.2 16.7,54.2 7.5,23.5" stroke="#FFFFFF" strokeWidth="0.8" strokeDasharray="2 2" />
        </g>

        {/* Data Nodes */}
        <g opacity="0.4">
          <circle cx="32" cy="22" r="2" fill="#FFFFFF" />
          <circle cx="41" cy="28.5" r="2" fill="#FFFFFF" />
          <circle cx="37.6" cy="39" r="2" fill="#FFFFFF" />
          <circle cx="26.4" cy="39" r="2" fill="#FFFFFF" />
          <circle cx="23" cy="28.5" r="2" fill="#FFFFFF" />
          <circle cx="32" cy="6" r="1.5" fill="#FFFFFF" />
          <circle cx="56.5" cy="23.5" r="1.5" fill="#FFFFFF" />
          <circle cx="7.5" cy="23.5" r="1.5" fill="#FFFFFF" />
        </g>

        {/* Rising Bar Chart */}
        <g>
          <rect x="19.5" y="34" width="5" height="13" rx="1.5" fill="url(#logo-g-bar1)" />
          <rect x="29.5" y="27" width="5" height="20" rx="1.5" fill="url(#logo-g-bar2)" />
          <rect x="39.5" y="18" width="5" height="29" rx="1.5" fill="url(#logo-g-bar3)" />
        </g>

        {/* Rising Trend Line and Arrow */}
        <g filter="url(#logo-glow)">
          <path d="M 14 44 C 26 38, 38 24, 50 14" stroke="url(#logo-g-trend)" strokeWidth="3" strokeLinecap="round" />
          <path d="M 43 14 L 50 13 L 49 21" stroke="url(#logo-g-trend)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        </g>
      </svg>
    </div>
  );

  if (variant === "mark") return <div className={`group ${className}`}>{Mark}</div>;

  return (
    <div className={`group flex items-center gap-3 ${className}`}>
      {Mark}
      <div className="leading-tight">
        <p
          className={[
            s.titleText,
            "font-heading font-extrabold tracking-tight text-ink-50",
            "transition-colors group-hover:text-white",
          ].join(" ")}
        >
          Football<span className="text-brand"> Quant</span>AI
        </p>
        {withSubtitle ? (
          <p className={[s.subText, "tracking-[0.22em] text-ink-400 font-semibold uppercase"].join(" ")}>
            DATA · MODEL · EDGE
          </p>
        ) : null}
      </div>
    </div>
  );
}
