/**
 * i18n 公共出口
 *
 * 大多数代码用 `import { useLanguage } from "@/lib/i18n"` 取 hook；
 * 仅在确实需要 SSR / 静态取值时才用 `getDict`（从 server.ts 走）。
 */

export { LanguageProvider, useLanguage, SUPPORTED_LOCALES } from "./LanguageProvider";
export type { Locale, Dict, FaqItem } from "./_types";

// Re-export the server-safe dict bag for callers that need a static value
// (SEO metadata builders, sitemap, etc.).
export { DICTS, getDict } from "./server";
