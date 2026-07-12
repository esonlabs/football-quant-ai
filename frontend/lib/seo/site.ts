/**
 * SEO 站点配置
 *
 * 集中管理站点元数据默认值。所有 SEO 页面通过 buildSeoMetadata 引用这里的值，
 * 避免散落的硬编码字符串。
 */

export const SITE = {
  name: process.env.NEXT_PUBLIC_SITE_NAME || "Football Quant AI",
  url:
    (process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000").replace(
      /\/+$/,
      "",
    ),
  locale: process.env.NEXT_PUBLIC_DEFAULT_LOCALE || "en",
  language: process.env.NEXT_PUBLIC_CONTENT_LANGUAGE || "en",
  description:
    "Football probability analysis, historical match data, model backtesting and free calculators for football data research. All results are educational references, not betting advice.",
  indexable:
    (process.env.NEXT_PUBLIC_ENABLE_SEO_INDEX || "true").toLowerCase() !==
    "false",
  adsEnabled:
    (process.env.NEXT_PUBLIC_ENABLE_ADS || "false").toLowerCase() === "true",
  affiliateEnabled:
    (process.env.NEXT_PUBLIC_ENABLE_AFFILIATE || "false").toLowerCase() ===
    "true",
  analyticsEnabled:
    (process.env.NEXT_PUBLIC_ENABLE_ANALYTICS || "false").toLowerCase() ===
    "true",
  gaId: process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID || "",
  adsense: {
    client: process.env.NEXT_PUBLIC_GOOGLE_ADSENSE_CLIENT_ID || "",
    top: process.env.NEXT_PUBLIC_GOOGLE_ADSENSE_SLOT_TOP || "",
    inArticle:
      process.env.NEXT_PUBLIC_GOOGLE_ADSENSE_SLOT_IN_ARTICLE || "",
    sidebar: process.env.NEXT_PUBLIC_GOOGLE_ADSENSE_SLOT_SIDEBAR || "",
    footer: process.env.NEXT_PUBLIC_GOOGLE_ADSENSE_SLOT_FOOTER || "",
  },
  affiliates: {
    apiFootball: process.env.NEXT_PUBLIC_AFFILIATE_API_FOOTBALL_URL || "",
    sportmonks: process.env.NEXT_PUBLIC_AFFILIATE_SPORTMONKS_URL || "",
    dataTools: process.env.NEXT_PUBLIC_AFFILIATE_DATA_TOOLS_URL || "",
    vpn: process.env.NEXT_PUBLIC_AFFILIATE_VPN_URL || "",
  },
};

export const SUPPORTED_LOCALES = ["en", "zh"] as const;
export type Locale = (typeof SUPPORTED_LOCALES)[number];
