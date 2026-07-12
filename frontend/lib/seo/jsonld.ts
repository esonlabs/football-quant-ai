/**
 * JSON-LD 结构化数据工厂
 *
 * 只生成合法 JSON-LD 对象,不嵌入虚假评价 / 评分 / 作者。
 * 输出供 <JsonLd /> 组件 serialize 注入。
 */

import { SITE } from "./site";

function stripUndefined<T extends Record<string, unknown>>(o: T): T {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(o)) {
    if (v === undefined || v === null) continue;
    if (typeof v === "string" && v === "") continue;
    out[k] = v;
  }
  return out as T;
}

export function webSiteLd(opts?: { searchPath?: string }) {
  return stripUndefined({
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: SITE.name,
    url: SITE.url,
    inLanguage: SITE.language,
    description: SITE.description,
    potentialAction: opts?.searchPath
      ? {
          "@type": "SearchAction",
          target: `${SITE.url}${opts.searchPath}?q={search_term_string}`,
          "query-input": "required name=search_term_string",
        }
      : undefined,
  });
}

export function organizationLd() {
  return {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: SITE.name,
    url: SITE.url,
    logo: `${SITE.url}/og-default.svg`,
  };
}

export interface BreadcrumbItem {
  name: string;
  url: string;
}

export function breadcrumbLd(items: BreadcrumbItem[]) {
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: items.map((it, idx) => ({
      "@type": "ListItem",
      position: idx + 1,
      name: it.name,
      item: it.url,
    })),
  };
}

export interface FaqItem {
  question?: string;
  answer?: string;
  q?: string;
  a?: string;
}

export function faqLd(items: FaqItem[]) {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: items.map((it) => {
      const question = it.question ?? it.q ?? "";
      const answer = it.answer ?? it.a ?? "";
      return {
        "@type": "Question",
        name: question,
        acceptedAnswer: { "@type": "Answer", text: answer },
      };
    }),
  };
}

export function articleLd(opts: {
  title: string;
  description: string;
  path: string;
  datePublished?: string;
  dateModified?: string;
}) {
  return stripUndefined({
    "@context": "https://schema.org",
    "@type": "Article",
    headline: opts.title,
    description: opts.description,
    mainEntityOfPage: { "@type": "WebPage", "@id": opts.path },
    datePublished: opts.datePublished,
    dateModified: opts.dateModified || opts.datePublished,
    author: { "@type": "Organization", name: SITE.name },
    publisher: {
      "@type": "Organization",
      name: SITE.name,
      logo: { "@type": "ImageObject", url: `${SITE.url}/og-default.svg` },
    },
  });
}

export function sportsEventLd(opts: {
  name: string;
  homeTeam: string;
  awayTeam: string;
  startDate?: string;
  competition?: string;
  venue?: string;
  path: string;
}) {
  return stripUndefined({
    "@context": "https://schema.org",
    "@type": "SportsEvent",
    name: opts.name,
    url: opts.path,
    startDate: opts.startDate,
    homeTeam: { "@type": "SportsTeam", name: opts.homeTeam },
    awayTeam: { "@type": "SportsTeam", name: opts.awayTeam },
    sport: "Football",
    ...(opts.competition
      ? { partOfSeries: { "@type": "SportsOrganization", name: opts.competition } }
      : {}),
    ...(opts.venue ? { location: { "@type": "Place", name: opts.venue } } : {}),
  });
}

export function sportsTeamLd(opts: {
  name: string;
  slug: string;
  league?: string;
}) {
  return stripUndefined({
    "@context": "https://schema.org",
    "@type": "SportsTeam",
    name: opts.name,
    url: `${SITE.url}/teams/${opts.slug}`,
    sport: "Football",
    ...(opts.league
      ? { memberOf: { "@type": "SportsOrganization", name: opts.league } }
      : {}),
  });
}

export function datasetLd(opts: {
  name: string;
  description: string;
  path: string;
}) {
  return {
    "@context": "https://schema.org",
    "@type": "Dataset",
    name: opts.name,
    description: opts.description,
    url: opts.path,
    creator: { "@type": "Organization", name: SITE.name },
    distribution: [
      {
        "@type": "DataDownload",
        encodingFormat: "text/csv",
        contentUrl: `${SITE.url}/coverage`,
      },
    ],
  };
}

export function softwareApplicationLd(opts: {
  name: string;
  description: string;
  path: string;
  category?: string;
}) {
  return {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: opts.name,
    description: opts.description,
    url: opts.path,
    applicationCategory: opts.category || "UtilitiesApplication",
    operatingSystem: "Web",
    offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  };
}

export function howToLd(opts: {
  name: string;
  steps: { name: string; text: string }[];
  path: string;
}) {
  return {
    "@context": "https://schema.org",
    "@type": "HowTo",
    name: opts.name,
    url: opts.path,
    step: opts.steps.map((s, i) => ({
      "@type": "HowToStep",
      position: i + 1,
      name: s.name,
      text: s.text,
    })),
  };
}
