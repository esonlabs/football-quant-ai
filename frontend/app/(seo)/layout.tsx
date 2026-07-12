/**
 * SEO 路由 group 的根 layout
 *
 * 与全局 layout 嵌套,只为 SEO 路由提供 group-level metadata baseline,
 * 比如统一 prepend "Football data research" 关键词。
 */
import type { Metadata } from "next";
import { SITE } from "@/lib/seo/site";

export const metadata: Metadata = {
  metadataBase: new URL(SITE.url),
  keywords: [
    "football data research",
    "football probability",
    "xG",
    "Elo ratings",
    "Poisson model",
    "Dixon-Coles",
    "Kelly criterion",
    "implied probability",
  ],
  openGraph: {
    siteName: SITE.name,
    type: "website",
  },
  alternates: {
    canonical: "/",
  },
};

export default function SeoLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
