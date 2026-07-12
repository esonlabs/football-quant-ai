"use client";

/**
 * 赔率输入面板：让用户输入比赛信息和赔率。
 *
 * 关键约束：
 * - 用户可以**手动**输入真实赔率（manual），或选择从数据库读取。
 * - 当选择数据库读取且数据库没有该场比赛赔率时，UI 提示用户
 *   需要手动输入，**绝不**自动生成赔率。
 */
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Calculator, Loader2, RefreshCw, Search } from "lucide-react";
import {
  ApiError,
  getCompetitions,
  getMatchOdds,
  getTeams,
} from "@/lib/api";
import type {
  Competition,
  MarketOdds,
  OddsProviderId,
  Team,
} from "@/lib/types";
import { useLanguage } from "@/lib/i18n";
import { translateName, normalizeToEn } from "@/lib/i18n/names";

interface OddsInputPanelProps {
  submitting: boolean;
  onSubmit: (payload: {
    competition: string;
    home_team: string;
    away_team: string;
    match_date: string;
    market_odds: MarketOdds;
    odds_provider: string;
    kelly_multiplier: number;
    max_exposure: number;
  }) => void;
  onLoadFromDb: (params: {
    competition: string;
    home_team: string;
    away_team: string;
    match_date: string;
  }) => void;
  dbLookup: { state: "idle" | "loading" | "found" | "missing"; message?: string };
}

const PROVIDER_OPTIONS: { value: OddsProviderId; label: string }[] = [
  { value: "manual", label: "手动输入" },
  { value: "market_average", label: "数据库市场均值" },
  { value: "bet365", label: "Bet365" },
  { value: "pinnacle", label: "Pinnacle" },
  { value: "william_hill", label: "William Hill" },
  { value: "betway", label: "Betway" },
  { value: "interwetten", label: "Interwetten" },
];

export function OddsInputPanel({
  submitting,
  onSubmit,
  onLoadFromDb,
  dbLookup,
}: OddsInputPanelProps) {
  const { t, locale } = useLanguage();
  const searchParams = useSearchParams();
  const [autoSubmitted, setAutoSubmitted] = useState(false);
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [teamsByCompetition, setTeamsByCompetition] = useState<Record<string, Team[]>>({});
  const [competition, setCompetition] = useState<string>("");
  const [homeTeam, setHomeTeam] = useState<string>("");
  const [awayTeam, setAwayTeam] = useState<string>("");
  const [matchDate, setMatchDate] = useState<string>("");
  const [oddsProvider, setOddsProvider] = useState<OddsProviderId>("manual");
  const [homeOdds, setHomeOdds] = useState<string>("");
  const [drawOdds, setDrawOdds] = useState<string>("");
  const [awayOdds, setAwayOdds] = useState<string>("");
  const [kellyMultiplier, setKellyMultiplier] = useState<number>(0.25);
  const [maxExposure, setMaxExposure] = useState<number>(0.02);
  const [apiError, setApiError] = useState<string | null>(null);

  // Auto populate and submit when searchParams are present
  useEffect(() => {
    const searchComp = searchParams.get("competition");
    const searchHome = searchParams.get("home_team");
    const searchAway = searchParams.get("away_team");
    const searchDate = searchParams.get("match_date") || "";

    if (searchComp && searchHome && searchAway && !autoSubmitted) {
      setAutoSubmitted(true);
      setCompetition(searchComp);
      setHomeTeam(searchHome);
      setAwayTeam(searchAway);
      setMatchDate(searchDate);
      setOddsProvider("market_average");

      onLoadFromDb({
        competition: normalizeToEn(searchComp),
        home_team: normalizeToEn(searchHome),
        away_team: normalizeToEn(searchAway),
        match_date: searchDate,
      });

      onSubmit({
        competition: normalizeToEn(searchComp),
        home_team: normalizeToEn(searchHome),
        away_team: normalizeToEn(searchAway),
        match_date: searchDate,
        market_odds: { home: null, draw: null, away: null },
        odds_provider: "market_average",
        kelly_multiplier: kellyMultiplier,
        max_exposure: maxExposure,
      });
    }
  }, [searchParams, autoSubmitted, onLoadFromDb, onSubmit, kellyMultiplier, maxExposure]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const comps = await getCompetitions();
        if (cancelled) return;
        setCompetitions(comps);
        if (comps.length > 0) {
          const hasWorldCup = comps.some((c) => c.competition === "World Cup");
          const top = hasWorldCup
            ? comps.find((c) => c.competition === "World Cup")
            : [...comps].sort((a, b) => b.match_count - a.match_count)[0];
          if (top) {
            setCompetition(top.competition);
          }
        }
      } catch (e) {
        if (!cancelled) {
          setApiError(e instanceof ApiError ? e.message : "无法加载赛事列表");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!competition) return;
    let cancelled = false;
    (async () => {
      try {
        const teams = await getTeams({ competition, limit: 80 });
        if (!cancelled) {
          setTeamsByCompetition((prev) => ({ ...prev, [competition]: teams }));
        }
      } catch {
        if (!cancelled) {
          setTeamsByCompetition((prev) => ({ ...prev, [competition]: [] }));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [competition]);

  const teamOptions = useMemo(() => teamsByCompetition[competition] || [], [teamsByCompetition, competition]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);
    if (!competition || !homeTeam || !awayTeam || !matchDate) {
      setApiError("请填写完整的比赛信息。");
      return;
    }
    if (homeTeam === awayTeam) {
      setApiError("主队和客队不能相同。");
      return;
    }
    let marketOdds: MarketOdds;
    if (oddsProvider === "manual") {
      const h = parseFloat(homeOdds);
      const d = parseFloat(drawOdds);
      const a = parseFloat(awayOdds);
      if (!Number.isFinite(h) || h <= 1.01) {
        setApiError("主胜赔率必须 > 1.01。");
        return;
      }
      if (!Number.isFinite(d) || d <= 1.01) {
        setApiError("平局赔率必须 > 1.01。");
        return;
      }
      if (!Number.isFinite(a) || a <= 1.01) {
        setApiError("客胜赔率必须 > 1.01。");
        return;
      }
      marketOdds = { home: h, draw: d, away: a };
    } else {
      // 数据库读取模式：不传 market_odds；后端会去拉
      marketOdds = { home: null, draw: null, away: null };
    }
    onSubmit({
      competition: normalizeToEn(competition),
      home_team: normalizeToEn(homeTeam),
      away_team: normalizeToEn(awayTeam),
      match_date: matchDate,
      market_odds: marketOdds,
      odds_provider: oddsProvider,
      kelly_multiplier: kellyMultiplier,
      max_exposure: maxExposure,
    });
  };

  const handleDbLookup = () => {
    if (!competition || !homeTeam || !awayTeam) return;
    onLoadFromDb({
      competition: normalizeToEn(competition),
      home_team: normalizeToEn(homeTeam),
      away_team: normalizeToEn(awayTeam),
      match_date: matchDate,
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="card space-y-4 p-5 border-ink-700/60 bg-ink-850/50 shadow-glass"
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Field label={t("oddsInput.competition")}>
          <select
            value={competition}
            onChange={(e) => {
              setCompetition(e.target.value);
              setHomeTeam("");
              setAwayTeam("");
            }}
            className="select"
          >
            {competitions.length === 0 ? <option value="">{t("common.all") === "All" ? "No leagues yet" : "暂无联赛"}</option> : null}
            {competitions.map((c) => (
              <option key={c.competition} value={c.competition}>
                {translateName(c.competition, locale)}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t("oddsInput.homeTeam")}>
          <input
            list={`home-teams-${competition}`}
            value={homeTeam}
            onChange={(e) => setHomeTeam(e.target.value)}
            className="input"
            placeholder={t("predictForm.placeholderHome")}
          />
          <datalist id={`home-teams-${competition}`}>
            {teamOptions.map((t) => (
              <option key={`h-${t.team}`} value={translateName(t.team, locale)} />
            ))}
          </datalist>
        </Field>
        <Field label={t("oddsInput.awayTeam")}>
          <input
            list={`away-teams-${competition}`}
            value={awayTeam}
            onChange={(e) => setAwayTeam(e.target.value)}
            className="input"
            placeholder={t("predictForm.placeholderAway")}
          />
          <datalist id={`away-teams-${competition}`}>
            {teamOptions.map((t) => (
              <option key={`a-${t.team}`} value={translateName(t.team, locale)} />
            ))}
          </datalist>
        </Field>
      </div>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Field label={t("oddsInput.matchDate")}>
          <input
            type="date"
            value={matchDate}
            onChange={(e) => setMatchDate(e.target.value)}
            className="input"
          />
        </Field>
        <Field label={t("oddsInput.bookmaker")}>
          <select
            value={oddsProvider}
            onChange={(e) => setOddsProvider(e.target.value as OddsProviderId)}
            className="select"
          >
            {PROVIDER_OPTIONS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
        </Field>
        <Field
          label={t("oddsInput.loadFromDb")}
          hint="使用此按钮查询数据库是否存在这场比赛的真实赔率。"
        >
          <button
            type="button"
            onClick={handleDbLookup}
            disabled={!competition || !homeTeam || !awayTeam || dbLookup.state === "loading"}
            className="btn-secondary inline-flex items-center gap-2"
          >
            {dbLookup.state === "loading" ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Search className="h-4 w-4" />
            )}
            <span>{dbLookup.state === "loading" ? t("oddsInput.looking") : t("oddsInput.loadFromDb")}</span>
          </button>
        </Field>
      </div>

      {oddsProvider === "manual" ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Field label="主胜赔率（十进制）" hint="例：2.10 表示押 1 收 2.10。必须 > 1.01。">
            <input
              type="number"
              step={0.01}
              min={1.01}
              value={homeOdds}
              onChange={(e) => setHomeOdds(e.target.value)}
              className="input"
              placeholder="2.10"
            />
          </Field>
          <Field label="平局赔率（十进制）" hint="例：3.40。必须 > 1.01。">
            <input
              type="number"
              step={0.01}
              min={1.01}
              value={drawOdds}
              onChange={(e) => setDrawOdds(e.target.value)}
              className="input"
              placeholder="3.40"
            />
          </Field>
          <Field label="客胜赔率（十进制）" hint="例：3.60。必须 > 1.01。">
            <input
              type="number"
              step={0.01}
              min={1.01}
              value={awayOdds}
              onChange={(e) => setAwayOdds(e.target.value)}
              className="input"
              placeholder="3.60"
            />
          </Field>
        </div>
      ) : (
        <div className="rounded-md border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-[11px] text-amber-200/80">
          已选择「{PROVIDER_OPTIONS.find((p) => p.value === oddsProvider)?.label}」：
          系统会从数据库读取这场比赛的对应博彩公司赔率。
          {dbLookup.state === "missing" ? (
            <span className="block mt-1 text-rose-300/85">
              ⚠ {dbLookup.message || "数据库未找到这场比赛或该博彩公司没有赔率。"}
              请切换到「手动输入」并填写真实赔率，或更换赔率来源。
            </span>
          ) : null}
          {dbLookup.state === "found" ? (
            <span className="block mt-1 text-emerald-300/85">
              ✓ {dbLookup.message || "数据库中已找到这场比赛的赔率，点击「分析赔率价值」即可。"}
            </span>
          ) : null}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Field label="Kelly 分数系数" hint="默认 0.25（即 1/4 Kelly）。越大越接近原始 Kelly。">
          <input
            type="number"
            step={0.05}
            min={0.05}
            max={1.0}
            value={kellyMultiplier}
            onChange={(e) => setKellyMultiplier(parseFloat(e.target.value || "0.25"))}
            className="input"
          />
        </Field>
        <Field label="最大理论资金暴露" hint="即使 Kelly 更高，最终建议暴露也不会超过此值。默认 2%。">
          <input
            type="number"
            step={0.005}
            min={0.005}
            max={0.1}
            value={maxExposure}
            onChange={(e) => setMaxExposure(parseFloat(e.target.value || "0.02"))}
            className="input"
          />
        </Field>
      </div>

      {apiError ? (
        <div className="rounded-md border border-rose-500/25 bg-rose-500/5 px-3 py-2 text-[11.5px] text-rose-300">
          {apiError}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="submit"
          disabled={submitting || !competition || !homeTeam || !awayTeam || !matchDate}
          className="btn-primary inline-flex items-center gap-2"
        >
          {submitting ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
          ) : (
            <Calculator className="h-4 w-4" aria-hidden />
          )}
          <span>{submitting ? t("oddsInput.submitting") : t("oddsInput.submit")}</span>
        </button>
        <button
          type="button"
          onClick={() => {
            setHomeOdds("");
            setDrawOdds("");
            setAwayOdds("");
            setHomeTeam("");
            setAwayTeam("");
          }}
          className="btn-secondary inline-flex items-center gap-1.5"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden />
          <span>{t("common.cancel") === "Cancel" ? "Reset" : "重置"}</span>
        </button>
        <p className="text-[10.5px] text-ink-500 ml-auto leading-relaxed max-w-md">
          本系统不提供任何保证性结果。EV、Edge、Kelly 仅作为数据分析参考，**不构成投注建议**。
        </p>
      </div>
    </form>
  );
}

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <p className="label text-ink-300">{label}</p>
      {children}
      {hint ? <p className="text-[10.5px] text-ink-500 leading-relaxed">{hint}</p> : null}
    </div>
  );
}
