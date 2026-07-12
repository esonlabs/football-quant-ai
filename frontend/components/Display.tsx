"use client";

/**
 * DisplayNumber
 *
 * A large, bold "26-style" display numeral. Used in the hero to convey
 * a strong sense of "sports event / data" without copying any official
 * mark. Stack two of these (e.g. "FOOTBALL" "DATA") to compose a
 * WC26-inspired lockup.
 *
 * Renders as an inline-block with proper line height so two stacked
 * DisplayNumbers take their natural size — no absolute positioning,
 * no ghost/offset duplicate, no overlap between siblings.
 */
export function DisplayNumber({
  text,
  subtitle,
  className = "",
  textClassName = "",
  variant = "brand",
}: {
  text: string;
  subtitle?: string;
  className?: string;
  textClassName?: string;
  /**
   * Visual treatment:
   *  - "brand"  : solid brand-gold (the most readable, WC26 stadium-mark style)
   *  - "shine"  : gold→white→gold animated shine
   *  - "ghost"  : muted white, used as the secondary line in a lockup
   */
  variant?: "brand" | "shine" | "ghost";
}) {
  const variantClass =
    variant === "shine"
      ? "text-shine"
      : variant === "ghost"
      ? "text-ink-50 [text-shadow:0_4px_12px_rgba(255,255,255,0.08)]"
      : "text-brand [text-shadow:0_4px_18px_rgba(255,196,0,0.25)]";

  return (
    <div className={`relative inline-block leading-[0.92] ${className}`}>
      <span
        className={[
          "block font-heading font-black tracking-[-0.04em]",
          variantClass,
          textClassName,
        ].join(" ")}
        style={{ wordBreak: "keep-all" }}
      >
        {text}
      </span>
      {subtitle ? (
        <span className="mt-3 block text-[10px] sm:text-[11px] tracking-[0.32em] text-ink-400 font-bold uppercase">
          {subtitle}
        </span>
      ) : null}
    </div>
  );
}

/**
 * Marquee
 *
 * A horizontally scrolling "announcement" strip — like the LA FWC26
 * fan-festival marquee.
 */
export function Marquee({
  items,
  className = "",
}: {
  items: string[];
  className?: string;
}) {
  const doubled = [...items, ...items];
  return (
    <div
      className={[
        "relative w-full overflow-hidden border-y border-white/8 bg-ink-925",
        "py-2.5",
        className,
      ].join(" ")}
    >
      <div className="marquee-track">
        {doubled.map((it, i) => (
          <span
            key={i}
            className="inline-flex items-center gap-3 text-[11px] font-bold tracking-[0.18em] text-ink-300 uppercase"
          >
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-brand shadow-glow-lax" />
            {it}
          </span>
        ))}
      </div>
      {/* Edge fades */}
      <div className="pointer-events-none absolute inset-y-0 left-0 w-16 bg-gradient-to-r from-ink-950 to-transparent" />
      <div className="pointer-events-none absolute inset-y-0 right-0 w-16 bg-gradient-to-l from-ink-950 to-transparent" />
    </div>
  );
}

/**
 * SectionTitle
 *
 * WC26-style section header: tiny eyebrow label + huge display title.
 */
export function SectionTitle({
  eyebrow,
  title,
  description,
  align = "left",
  className = "",
}: {
  eyebrow?: string;
  title: React.ReactNode;
  description?: React.ReactNode;
  align?: "left" | "center";
  className?: string;
}) {
  return (
    <div
      className={[
        align === "center" ? "text-center items-center" : "text-left items-start",
        "flex flex-col gap-2",
        className,
      ].join(" ")}
    >
      {eyebrow ? (
        <span className="inline-flex items-center gap-2 text-[11px] font-bold tracking-[0.32em] text-brand uppercase">
          <span className="inline-block h-[2px] w-8 bg-gradient-to-r from-c26-lax via-c26-mex to-c26-mia" />
          {eyebrow}
        </span>
      ) : null}
      <h2 className="font-heading text-2xl sm:text-3xl font-extrabold tracking-tight text-ink-50 sm:leading-tight">
        {title}
      </h2>
      {description ? (
        <p className="max-w-2xl text-sm text-ink-400 leading-relaxed">{description}</p>
      ) : null}
    </div>
  );
}
