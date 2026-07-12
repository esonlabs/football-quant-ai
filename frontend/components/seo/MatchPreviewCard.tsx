import Link from "next/link";
import { slugifyTeamName } from "@/lib/seo/slug";

export interface MatchPreviewCardData {
  id?: number | string | null;
  home: string;
  away: string;
  date?: string | null;
  competition?: string | null;
  home_goals?: number | null;
  away_goals?: number | null;
  status?: string | null;
}

export function MatchPreviewCard({ m }: { m: MatchPreviewCardData }) {
  const homeSlug = slugifyTeamName(m.home);
  const awaySlug = slugifyTeamName(m.away);
  const ds = (m.date || "").slice(0, 10);
  const matchSlug = ds
    ? `${homeSlug}-vs-${awaySlug}-${ds}`
    : `${homeSlug}-vs-${awaySlug}`;
  const hasResult =
    typeof m.home_goals === "number" && typeof m.away_goals === "number";
  return (
    <Link
      href={`/matches/${matchSlug}`}
      className="flex flex-col gap-1 rounded-md border border-ink-700 bg-ink-850 px-3 py-2 text-sm text-ink-200 hover:border-accent-home"
    >
      <div className="flex items-center justify-between text-[11px] text-ink-400">
        <span>{m.competition || "match"}</span>
        <span>{ds || "TBD"}</span>
      </div>
      <div className="flex items-center justify-between">
        <span className="font-medium">{m.home}</span>
        <span className="text-xs text-ink-400">
          {hasResult ? `${m.home_goals} - ${m.away_goals}` : "vs"}
        </span>
        <span className="font-medium">{m.away}</span>
      </div>
      {m.status && (
        <div className="text-[10px] uppercase tracking-wider text-ink-500">
          {m.status}
        </div>
      )}
    </Link>
  );
}
