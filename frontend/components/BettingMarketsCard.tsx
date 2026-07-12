"use client";

import { useLanguage } from "@/lib/i18n";
import type { PredictionResponse } from "@/lib/types";

interface BettingMarketsCardProps {
  prediction: PredictionResponse;
}

export function BettingMarketsCard({ prediction }: BettingMarketsCardProps) {
  const { t, locale } = useLanguage();
  const fontClass = locale === "zh" ? "font-zh" : "";

  const markets = prediction.betting_markets;
  if (!markets) return null;

  const fmtPct = (v: number) => `${(v * 100).toFixed(1)}%`;
  const fmtOdds = (v: number) => {
    if (v <= 0) return "—";
    return (1 / v).toFixed(2);
  };

  return (
    <div className="card p-6 border-ink-700/50 bg-ink-850/60 shadow-glass space-y-6">
      <h3 className={`font-heading text-sm font-bold uppercase tracking-wider text-ink-300 border-b border-ink-700/35 pb-2.5 ${fontClass}`}>
        {t("bettingMarkets.title")}
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Double Chance */}
        <div className="space-y-3">
          <h4 className={`text-xs font-bold uppercase tracking-wider text-ink-400 ${fontClass}`}>
            {t("bettingMarkets.doubleChance")}
          </h4>
          <div className="space-y-2.5">
            <MarketRow
              label={t("bettingMarkets.doubleChanceHomeDraw")}
              prob={markets.double_chance.home_or_draw}
              colorClass="bg-emerald-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.doubleChanceAwayDraw")}
              prob={markets.double_chance.away_or_draw}
              colorClass="bg-indigo-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.doubleChanceHomeAway")}
              prob={markets.double_chance.home_or_away}
              colorClass="bg-amber-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
          </div>
        </div>

        {/* Both Teams to Score */}
        <div className="space-y-3">
          <h4 className={`text-xs font-bold uppercase tracking-wider text-ink-400 ${fontClass}`}>
            {t("bettingMarkets.bothTeamsToScore")}
          </h4>
          <div className="space-y-2.5">
            <MarketRow
              label={t("bettingMarkets.bttsYes")}
              prob={markets.both_teams_to_score.yes}
              colorClass="bg-sky-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.bttsNo")}
              prob={markets.both_teams_to_score.no}
              colorClass="bg-rose-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
          </div>
        </div>

        {/* Draw No Bet */}
        <div className="space-y-3">
          <h4 className={`text-xs font-bold uppercase tracking-wider text-ink-400 ${fontClass}`}>
            {t("bettingMarkets.drawNoBet")}
          </h4>
          <div className="space-y-2.5">
            <MarketRow
              label={t("bettingMarkets.dnbHome")}
              prob={markets.draw_no_bet.home_win}
              colorClass="bg-emerald-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.dnbAway")}
              prob={markets.draw_no_bet.away_win}
              colorClass="bg-indigo-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
          </div>
        </div>

        {/* Clean Sheet */}
        <div className="space-y-3">
          <h4 className={`text-xs font-bold uppercase tracking-wider text-ink-400 ${fontClass}`}>
            {t("bettingMarkets.cleanSheet")} & {t("bettingMarkets.winToNil")}
          </h4>
          <div className="space-y-2.5">
            <MarketRow
              label={t("bettingMarkets.cleanSheetHome")}
              prob={markets.clean_sheet.home}
              colorClass="bg-teal-500"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.cleanSheetAway")}
              prob={markets.clean_sheet.away}
              colorClass="bg-indigo-600"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.winToNilHome")}
              prob={markets.win_to_nil.home}
              colorClass="bg-emerald-600"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
            <MarketRow
              label={t("bettingMarkets.winToNilAway")}
              prob={markets.win_to_nil.away}
              colorClass="bg-violet-600"
              fmtPct={fmtPct}
              fmtOdds={fmtOdds}
              t={t}
            />
          </div>
        </div>
      </div>

      {/* Over / Under Goals */}
      <div className="space-y-3 pt-2">
        <h4 className={`text-xs font-bold uppercase tracking-wider text-ink-400 ${fontClass}`}>
          {t("bettingMarkets.overUnderGoals")}
        </h4>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <OverUnderCard label="0.5" data={markets.over_under_goals.ou0_5} fmtPct={fmtPct} fmtOdds={fmtOdds} t={t} />
          <OverUnderCard label="1.5" data={markets.over_under_goals.ou1_5} fmtPct={fmtPct} fmtOdds={fmtOdds} t={t} />
          <OverUnderCard label="2.5" data={markets.over_under_goals.ou2_5} fmtPct={fmtPct} fmtOdds={fmtOdds} t={t} />
          <OverUnderCard label="3.5" data={markets.over_under_goals.ou3_5} fmtPct={fmtPct} fmtOdds={fmtOdds} t={t} />
        </div>
      </div>
    </div>
  );
}

interface MarketRowProps {
  label: string;
  prob: number;
  colorClass: string;
  fmtPct: (v: number) => string;
  fmtOdds: (v: number) => string;
  t: (key: string) => string;
}

function MarketRow({ label, prob, colorClass, fmtPct, fmtOdds, t }: MarketRowProps) {
  return (
    <div className="space-y-1 bg-ink-900/30 p-2.5 rounded-lg border border-ink-800/40">
      <div className="flex justify-between text-xs font-medium text-ink-200">
        <span>{label}</span>
        <div className="flex gap-3 font-semibold text-ink-100">
          <span>{fmtPct(prob)}</span>
          <span className="text-accent-gold text-[10px] bg-accent-gold/10 px-1.5 py-0.5 rounded border border-accent-gold/15">
            {t("bettingMarkets.impliedOdds")}: {fmtOdds(prob)}
          </span>
        </div>
      </div>
      <div className="h-1.5 w-full bg-ink-800/70 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${colorClass}`}
          style={{ width: `${prob * 100}%` }}
        />
      </div>
    </div>
  );
}

interface OverUnderCardProps {
  label: string;
  data: { over: number; under: number };
  fmtPct: (v: number) => string;
  fmtOdds: (v: number) => string;
  t: (key: string) => string;
}

function OverUnderCard({ label, data, fmtPct, fmtOdds, t }: OverUnderCardProps) {
  return (
    <div className="bg-ink-900/30 rounded-xl p-3.5 border border-ink-800/50 space-y-3.5 shadow-sm">
      <div className="text-center font-heading text-xs font-bold text-ink-300 border-b border-ink-800/55 pb-1.5">
        {t("bettingMarkets.overUnderGoals")} {label}
      </div>

      <div className="grid grid-cols-2 gap-3 text-center">
        {/* Over */}
        <div className="space-y-1">
          <div className="text-[10px] uppercase font-bold text-ink-500">
            {t("bettingMarkets.over")} {label}
          </div>
          <div className="text-sm font-extrabold text-emerald-400">
            {fmtPct(data.over)}
          </div>
          <div className="text-[9px] text-accent-gold/80 font-mono bg-accent-gold/10 px-1 py-0.5 rounded inline-block">
            {fmtOdds(data.over)}
          </div>
        </div>

        {/* Under */}
        <div className="space-y-1">
          <div className="text-[10px] uppercase font-bold text-ink-500">
            {t("bettingMarkets.under")} {label}
          </div>
          <div className="text-sm font-extrabold text-indigo-400">
            {fmtPct(data.under)}
          </div>
          <div className="text-[9px] text-accent-gold/80 font-mono bg-accent-gold/10 px-1 py-0.5 rounded inline-block">
            {fmtOdds(data.under)}
          </div>
        </div>
      </div>
    </div>
  );
}
