/**
 * Sitemap 工具
 *
 * app/sitemap.ts 中调用 buildSitemapEntries 生成所有需要被搜索引擎收录的
 * 公开 URL。私有页面 (admin / account / billing / reports) 不会进入此列表。
 */

import { SITE } from "./site";
import { slugifyTeamName, slugifyLeagueName } from "./slug";

export interface SitemapEntry {
  url: string;
  lastModified?: Date;
  changeFrequency?:
    | "always"
    | "hourly"
    | "daily"
    | "weekly"
    | "monthly"
    | "yearly"
    | "never";
  priority?: number;
}

function abs(path: string): string {
  const base = SITE.url.replace(/\/+$/, "");
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}

export const STATIC_ROUTES: SitemapEntry[] = [
  { url: abs("/"), priority: 1.0, changeFrequency: "weekly" },
  { url: abs("/predict"), priority: 0.8, changeFrequency: "weekly" },
  { url: abs("/odds"), priority: 0.8, changeFrequency: "weekly" },
  { url: abs("/backtest"), priority: 0.7, changeFrequency: "weekly" },
  { url: abs("/coverage"), priority: 0.7, changeFrequency: "monthly" },
  { url: abs("/matches"), priority: 0.7, changeFrequency: "daily" },
  { url: abs("/world-cup"), priority: 0.9, changeFrequency: "monthly" },
  { url: abs("/leagues"), priority: 0.9, changeFrequency: "monthly" },
  { url: abs("/teams"), priority: 0.8, changeFrequency: "monthly" },
  { url: abs("/tools"), priority: 0.9, changeFrequency: "monthly" },
  { url: abs("/guides"), priority: 0.8, changeFrequency: "monthly" },
  { url: abs(
    "/tools/implied-probability",
  ), priority: 0.8, changeFrequency: "monthly" },
  { url: abs(
    "/tools/overround-calculator",
  ), priority: 0.8, changeFrequency: "monthly" },
  { url: abs("/tools/ev-calculator"), priority: 0.8, changeFrequency: "monthly" },
  {
    url: abs("/tools/kelly-calculator"),
    priority: 0.8,
    changeFrequency: "monthly",
  },
  { url: abs("/tools/elo-explainer"), priority: 0.7, changeFrequency: "monthly" },
  {
    url: abs("/tools/poisson-score-calculator"),
    priority: 0.7,
    changeFrequency: "monthly",
  },
  {
    url: abs("/tools/football-glossary"),
    priority: 0.8,
    changeFrequency: "monthly",
  },
  {
    url: abs("/free-football-prediction-tool"),
    priority: 0.9,
    changeFrequency: "monthly",
  },
  { url: abs("/about"), priority: 0.5, changeFrequency: "yearly" },
  { url: abs("/pricing"), priority: 0.6, changeFrequency: "monthly" },
];

export const LEAGUE_SLUGS = [
  "premier-league",
  "la-liga",
  "serie-a",
  "bundesliga",
  "ligue-1",
];

export const WORLDCUP_YEARS = [
  1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974, 1978, 1982,
  1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022, 2026,
];

export function leagueEntries(): SitemapEntry[] {
  return LEAGUE_SLUGS.map((slug) => ({
    url: abs(`/leagues/${slug}`),
    priority: 0.7,
    changeFrequency: "weekly",
  }));
}

export function worldcupYearEntries(): SitemapEntry[] {
  return WORLDCUP_YEARS.map((y) => ({
    url: abs(`/world-cup/${y}`),
    priority: 0.7,
    changeFrequency: "yearly",
  }));
}

/**
 * 动态生成球队 / 对阵 / 比赛 / 术语 / 指南的 sitemap 条目。
 * 接受从后端 /api/seo/* 拿到的数据,生成 slug 化 URL。
 */
export function dynamicEntries(
  data: {
    teams?: { name: string }[];
    matches?: { home: string; away: string; date: string }[];
    glossary?: { slug: string }[];
    guides?: { slug: string }[];
  },
  now: Date = new Date(),
): SitemapEntry[] {
  const entries: SitemapEntry[] = [];
  for (const t of data.teams || []) {
    const slug = slugifyTeamName(t.name);
    if (slug) {
      entries.push({
        url: abs(`/teams/${slug}`),
        lastModified: now,
        changeFrequency: "weekly",
        priority: 0.6,
      });
    }
  }
  for (const m of data.matches || []) {
    const home = slugifyTeamName(m.home);
    const away = slugifyTeamName(m.away);
    if (home && away) {
      const ds = (m.date || "").slice(0, 10);
      const slug = ds ? `${home}-vs-${away}-${ds}` : `${home}-vs-${away}`;
      entries.push({
        url: abs(`/matches/${slug}`),
        lastModified: now,
        changeFrequency: "weekly",
        priority: 0.5,
      });
      entries.push({
        url: abs(`/compare/${home}/${away}`),
        lastModified: now,
        changeFrequency: "monthly",
        priority: 0.5,
      });
    }
  }
  for (const g of data.glossary || []) {
    if (g.slug) {
      entries.push({
        url: abs(`/tools/football-glossary/${g.slug}`),
        lastModified: now,
        changeFrequency: "monthly",
        priority: 0.6,
      });
    }
  }
  for (const gd of data.guides || []) {
    if (gd.slug) {
      entries.push({
        url: abs(`/guides/${gd.slug}`),
        lastModified: now,
        changeFrequency: "monthly",
        priority: 0.7,
      });
    }
  }
  return entries;
}

export function buildSitemapEntries(
  data?: Parameters<typeof dynamicEntries>[0],
  now: Date = new Date(),
): SitemapEntry[] {
  return [...STATIC_ROUTES, ...leagueEntries(), ...worldcupYearEntries(), ...dynamicEntries(data || {}, now)];
}
