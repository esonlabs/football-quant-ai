/**
 * 统一 SEO metadata 工厂
 *
 * 所有 SEO 页面通过 buildSeoMetadata 构造 Next.js Metadata,
 * 保证 title / description / canonical / OG / Twitter / robots / keywords
 * 字段一致,避免散落的硬编码。
 */

import type { Metadata } from "next";
import { SITE } from "./site";

export interface BuildSeoMetadataOptions {
  title: string;
  description?: string;
  path?: string;
  image?: string;
  noIndex?: boolean;
  keywords?: string[];
  locale?: string;
  type?: "website" | "article";
  publishedTime?: string;
  modifiedTime?: string;
}

function ensureAbsoluteUrl(pathOrUrl: string): string {
  if (!pathOrUrl) return pathOrUrl;
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  const base = SITE.url.replace(/\/+$/, "");
  const p = pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`;
  return `${base}${p}`;
}

export function buildSeoMetadata(opts: BuildSeoMetadataOptions): Metadata {
  const {
    title,
    description,
    path = "/",
    image,
    noIndex = !SITE.indexable,
    keywords = [],
    locale = SITE.locale,
    type = "website",
    publishedTime,
    modifiedTime,
  } = opts;

  const fullTitle = title.includes(SITE.name)
    ? title
    : `${title} | ${SITE.name}`;

  const desc =
    description?.slice(0, 200) ||
    "Football probability analysis and historical match data for research and education.";

  const canonical = ensureAbsoluteUrl(path);
  const ogImage = ensureAbsoluteUrl(
    image || "/og-default.svg",
  );

  const meta: Metadata = {
    title: fullTitle,
    description: desc,
    keywords: keywords.length ? keywords : undefined,
    alternates: {
      canonical,
    },
    openGraph: {
      type,
      title: fullTitle,
      description: desc,
      url: canonical,
      siteName: SITE.name,
      locale,
      images: [{ url: ogImage, width: 1200, height: 630, alt: fullTitle }],
      ...(publishedTime ? { publishedTime } : {}),
      ...(modifiedTime ? { modifiedTime } : {}),
    },
    twitter: {
      card: "summary_large_image",
      title: fullTitle,
      description: desc,
      images: [ogImage],
    },
    robots: noIndex
      ? {
          index: false,
          follow: false,
          googleBot: { index: false, follow: false },
        }
      : {
          index: true,
          follow: true,
          googleBot: { index: true, follow: true, "max-snippet": -1, "max-image-preview": "large" },
        },
  };
  return meta;
}

export function withTitle(suffix: string): string {
  return `${suffix} | ${SITE.name}`;
}

export const DEFAULT_OG_IMAGE = "/og-default.svg";
