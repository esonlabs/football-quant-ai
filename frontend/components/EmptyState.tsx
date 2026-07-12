import { Inbox } from "lucide-react";
import type { ReactNode } from "react";

/**
 * Empty-state placeholder. Renders an icon, a title, and an optional
 * description / action. Use for "no data" or "API not reachable"
 * situations.
 */
export function EmptyState({
  title,
  description,
  action,
  icon,
  className = "",
}: {
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`card bg-ink-850/40 border-ink-700/50 flex flex-col items-center justify-center gap-3 px-6 py-12 text-center shadow-glass backdrop-blur ${className}`}
    >
      <div className="rounded-full bg-ink-950 border border-ink-700/60 p-4 text-accent-homeGlow shadow-[0_0_15px_rgba(99,102,241,0.1)]">
        {icon ?? <Inbox className="h-6 w-6" aria-hidden />}
      </div>
      <p className="font-heading text-base font-bold text-ink-200">{title}</p>
      {description ? (
        <div className="max-w-md text-xs text-ink-400 font-medium leading-relaxed">{description}</div>
      ) : null}
      {action ? <div className="pt-2">{action}</div> : null}
    </div>
  );
}
