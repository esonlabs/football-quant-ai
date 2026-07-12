"use client";

import { useEffect, useMemo, useState, useTransition } from "react";
import { ApiError, getCompetitions, getMatches, getTeams } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import { translateName, normalizeToEn } from "@/lib/i18n/names";
import type {
  Competition,
  MatchItem,
  MatchListParams,
  MatchListResponse,
  Team,
} from "@/lib/types";
import { MatchTable } from "@/components/MatchTable";
import { EmptyState } from "@/components/EmptyState";
import { LoadingState } from "@/components/LoadingState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";

const PAGE_SIZE = 50;

export function MatchesView() {
  const { locale } = useLanguage();
  const [competitions, setCompetitions] = useState<Competition[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [filters, setFilters] = useState<MatchListParams>({
    competition: undefined,
    season: undefined,
    team: undefined,
    limit: PAGE_SIZE,
    offset: 0,
  });
  const [data, setData] = useState<MatchListResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const [bootstrapped, setBootstrapped] = useState(false);

  // Bootstrap: load competition list (and a small team list for the
  // current competition once chosen).
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const list = await getCompetitions();
        if (cancelled) return;
        setCompetitions(list);
        const hasWorldCup = list.some((c) => c.competition === "World Cup");
        setFilters((f) => ({
          ...f,
          competition: f.competition ?? (hasWorldCup ? "World Cup" : list[0]?.competition),
        }));
      } catch (e) {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : "读取赛事列表失败");
      } finally {
        if (!cancelled) setBootstrapped(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Reload teams when competition changes.
  useEffect(() => {
    if (!filters.competition) {
      setTeams([]);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const ts = await getTeams({
          competition: filters.competition,
          limit: 80,
        });
        if (cancelled) return;
        setTeams(ts);
      } catch {
        if (!cancelled) return;
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filters.competition]);

  // Fetch matches whenever filters change.
  useEffect(() => {
    if (!filters.competition) {
      setData(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    (async () => {
      try {
        const res = await getMatches(filters);
        if (cancelled) return;
        setData(res);
      } catch (e) {
        if (cancelled) return;
        if (e instanceof ApiError) setError(e.message);
        else if (e instanceof Error) setError(e.message);
        else setError("请求失败");
        setData(null);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filters]);

  // Derive distinct seasons from the loaded matches. We could ask the
  // backend for distinct seasons, but a per-response list is fine for
  // this page.
  const seasonOptions = useMemo(() => {
    if (!data) return [] as string[];
    const set = new Set<string>();
    for (const m of data.items) {
      if (m.season) set.add(m.season);
    }
    return Array.from(set).sort();
  }, [data]);

  const updateFilter = <K extends keyof MatchListParams>(
    k: K,
    v: MatchListParams[K],
  ) => {
    let normalized = v;
    if (k === "team" && typeof v === "string") {
      normalized = normalizeToEn(v) as MatchListParams[K];
    }
    if (k === "competition" && typeof v === "string") {
      normalized = normalizeToEn(v) as MatchListParams[K];
    }
    setFilters((f) => ({ ...f, [k]: normalized, offset: 0 }));
  };

  const goPage = (newOffset: number) => {
    startTransition(() => {
      setFilters((f) => ({ ...f, offset: newOffset }));
    });
  };

  if (!bootstrapped) {
    return (
      <div className="space-y-3">
        <LoadingState label="正在读取赛事列表..." />
        <RiskDisclaimer />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header className="space-y-1">
        <h1 className="font-heading text-2xl font-extrabold text-ink-100">比赛数据</h1>
        <p className="text-sm text-ink-400 font-medium">
          浏览已归档的真实历史及未来赛程。可按赛事 / 赛季 / 球队进行联合检索。
        </p>
      </header>

      {/* Filters */}
      <section className="card p-5 border-ink-700/50 bg-ink-850/70 shadow-glass">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="label mb-1.5 block" htmlFor="f-comp">
              赛事
            </label>
            <select
              id="f-comp"
              className="input"
              value={filters.competition ?? ""}
              onChange={(e) =>
                updateFilter("competition", e.target.value || undefined)
              }
            >
              {competitions.length === 0 ? (
                <option value="">（暂无赛事）</option>
              ) : null}
              {competitions.map((c) => (
                <option key={c.competition} value={c.competition} className="bg-ink-900">
                  {translateName(c.competition, locale)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="f-season">
              赛季
            </label>
            <select
              id="f-season"
              className="input"
              value={filters.season ?? ""}
              onChange={(e) =>
                updateFilter("season", e.target.value || undefined)
              }
            >
              <option value="" className="bg-ink-900">全部赛季</option>
              {seasonOptions.map((s) => (
                <option key={s} value={s} className="bg-ink-900">
                  {s}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label mb-1.5 block" htmlFor="f-team">
              球队
            </label>
            <input
              id="f-team"
              list="team-list"
              className="input"
              value={filters.team ?? ""}
              onChange={(e) =>
                updateFilter("team", e.target.value || undefined)
              }
              placeholder="输入并搜索队名"
            />
            <datalist id="team-list">
              {teams.map((t) => (
                <option key={t.team} value={translateName(t.team, locale)} />
              ))}
            </datalist>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              className="btn-ghost w-full py-2.5"
              onClick={() =>
                setFilters({
                  competition: filters.competition,
                  season: undefined,
                  team: undefined,
                  limit: PAGE_SIZE,
                  offset: 0,
                })
              }
            >
              清空检索条件
            </button>
          </div>
        </div>
      </section>

      {error ? (
        <EmptyState
          title="查询失败"
          description={<p>{error}</p>}
        />
      ) : null}

      {loading ? (
        <div className="card p-6">
          <LoadingState label="正在加载比赛..." />
        </div>
      ) : null}

      {!loading && data ? (
        data.items.length > 0 ? (
          <MatchTable
            items={data.items}
            total={data.total}
            limit={data.limit}
            offset={data.offset}
            onPage={goPage}
          />
        ) : (
          <EmptyState
            title="没有匹配的比赛"
            description="请调整筛选条件后重试。"
          />
        )
      ) : null}

      {pending ? (
        <div className="text-center text-xs text-ink-500">翻页中...</div>
      ) : null}

      <RiskDisclaimer />
    </div>
  );
}
