/**
 * AdSense 广告位定义
 *
 * AdSlot 组件根据 slot id 查找这里的配置,本地 dev / 未配置时不渲染实际广告。
 */

import { SITE } from "./site";

export type AdSlotId = "top" | "in_article" | "sidebar" | "footer";

export interface AdSlotConfig {
  id: AdSlotId;
  label: string;
  adClient: string;
  adSlot: string;
  /** Tailwind class for outer wrapper, controls sizing. */
  className: string;
}

export function getAdSlots(): Record<AdSlotId, AdSlotConfig> {
  const a = SITE.adsense;
  return {
    top: {
      id: "top",
      label: "Top Banner",
      adClient: a.client,
      adSlot: a.top,
      className: "w-full min-h-[90px] my-4",
    },
    in_article: {
      id: "in_article",
      label: "In-Article",
      adClient: a.client,
      adSlot: a.inArticle,
      className: "w-full min-h-[120px] my-6",
    },
    sidebar: {
      id: "sidebar",
      label: "Sidebar",
      adClient: a.client,
      adSlot: a.sidebar,
      className: "w-full min-h-[250px] my-4",
    },
    footer: {
      id: "footer",
      label: "Footer",
      adClient: a.client,
      adSlot: a.footer,
      className: "w-full min-h-[90px] my-4",
    },
  };
}

export function isAdEnabled(id: AdSlotId): boolean {
  if (!SITE.adsEnabled) return false;
  const cfg = getAdSlots()[id];
  return Boolean(cfg.adClient && cfg.adSlot);
}
