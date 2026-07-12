import type { MetadataRoute } from "next";
import { SITE } from "@/lib/seo/site";

export default function robots(): MetadataRoute.Robots {
  if (!SITE.indexable) {
    return {
      rules: { userAgent: "*", disallow: "/" },
      sitemap: undefined,
    };
  }
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: [
          "/admin",
          "/admin/*",
          "/account",
          "/account/*",
          "/billing",
          "/billing/*",
          "/api",
          "/api/*",
          "/reports",
          "/auth",
          "/login",
        ],
      },
    ],
    sitemap: `${SITE.url}/sitemap.xml`,
    host: SITE.url,
  };
}
