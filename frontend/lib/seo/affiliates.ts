/**
 * Affiliate 推荐位配置
 *
 * 只在 env 全部配置好且开关为 true 时才会渲染,避免展示空 link / 占位 link。
 */

import { SITE } from "./site";

export interface AffiliateItem {
  id: string;
  title: string;
  description: string;
  url: string;
  cta: string;
  category: "data" | "tool" | "vpn" | "other";
}

export function getAffiliates(): AffiliateItem[] {
  if (!SITE.affiliateEnabled) return [];
  const a = SITE.affiliates;
  const out: AffiliateItem[] = [];
  if (a.apiFootball) {
    out.push({
      id: "api-football",
      title: "API-Football",
      description:
        "Live fixtures, results, lineups and odds from 900+ football leagues via a JSON API. Useful for developers building on top of open data.",
      url: a.apiFootball,
      cta: "View API-Football",
      category: "data",
    });
  }
  if (a.sportmonks) {
    out.push({
      id: "sportmonks",
      title: "SportMonks Football API",
      description:
        "Historical football statistics, league standings, top scorers and live score feeds for research and backtesting pipelines.",
      url: a.sportmonks,
      cta: "View SportMonks",
      category: "data",
    });
  }
  if (a.dataTools) {
    out.push({
      id: "data-tools",
      title: "Football Data Tools",
      description:
        "Premium CSV exports and advanced data cleaning tooling for analysts who need a fuller dataset than free sources provide.",
      url: a.dataTools,
      cta: "Explore Data Tools",
      category: "tool",
    });
  }
  if (a.vpn) {
    out.push({
      id: "vpn",
      title: "VPN for Researchers",
      description:
        "A privacy-friendly VPN for analysts and developers who travel and need consistent access to data sources. Optional recommendation.",
      url: a.vpn,
      cta: "View VPN",
      category: "vpn",
    });
  }
  return out;
}

export const AFFILIATE_DISCLAIMER =
  "Sponsored / Affiliate links. Recommendations are based on relevance to football data research. We do not guarantee the quality of any third-party product.";
