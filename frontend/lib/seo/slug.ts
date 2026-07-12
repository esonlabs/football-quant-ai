/**
 * Slug 工具函数
 *
 * 用于 SEO 路由:
 *   /world-cup/[year]                  - 年份直接
 *   /leagues/[leagueSlug]              - 联赛
 *   /teams/[teamSlug]                  - 球队
 *   /compare/[homeTeamSlug]/[awayTeamSlug] - 对阵
 *   /matches/[matchSlug]               - 比赛
 *   /tools/football-glossary/[termSlug] - 术语
 *   /guides/[slug]                     - 指南
 *
 * 规则:
 * - 全小写
 * - 去除非 ASCII 字母数字与连字符之外的字符
 * - 空格与下划线转连字符
 * - 多个连字符合并
 * - 中文 / 非拉丁字符保留为占位 ? - 通过 unslug 还原时直接原样返回
 */

const SAFE = "[a-z0-9\\-]+";

export function slugifyTeamName(name: string): string {
  if (!name) return "";
  return name
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "") // remove combining marks
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/['‘’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function slugifyLeagueName(name: string): string {
  return slugifyTeamName(name);
}

export function slugifyMatch(
  home: string,
  away: string,
  date: string,
): string {
  const hs = slugifyTeamName(home) || "home";
  const as = slugifyTeamName(away) || "away";
  const ds = (date || "").slice(0, 10);
  return ds ? `${hs}-vs-${as}-${ds}` : `${hs}-vs-${as}`;
}

export function slugifyTerm(term: string): string {
  return slugifyTeamName(term);
}

/**
 * 将 slug 还原为原始名
 *
 * 目前所有 SEO 页面都是 server component,直接拿数据库原始名进行匹配,
 * 此函数仅做回显时大小写 / 空格还原。
 */
export function unslugifyTeamName(slug: string): string {
  if (!slug) return "";
  return slug
    .split("-")
    .map((s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s))
    .join(" ");
}

export const SLUG_PATTERN = SAFE;
