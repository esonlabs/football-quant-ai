import type { MetadataRoute } from "next";
import {
  buildSitemapEntries,
  type SitemapEntry,
} from "@/lib/seo/sitemap";
import { getSeoWorldcup, getSeoLeagues, getSeoTeams, getSeoGlossary, getSeoGuides, getSeoMatches } from "@/lib/api";

export const dynamic = "force-dynamic";
export const revalidate = 3600;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [worldcup, leagues, teams, glossary, guides, matches] =
    await Promise.allSettled([
      getSeoWorldcup(),
      getSeoLeagues(),
      getSeoTeams(),
      getSeoGlossary(),
      getSeoGuides(),
      getSeoMatches(),
    ]);

  const data = {
    teams:
      teams.status === "fulfilled"
        ? teams.value.items.map((t) => ({ name: t.name }))
        : [],
    matches:
      matches.status === "fulfilled"
        ? matches.value.items.map((m) => ({
            home: m.home,
            away: m.away,
            date: m.date,
          }))
        : [],
    glossary:
      glossary.status === "fulfilled"
        ? glossary.value.items.map((g) => ({ slug: g.slug }))
        : [],
    guides:
      guides.status === "fulfilled"
        ? guides.value.items.map((g) => ({ slug: g.slug }))
        : [],
  };

  // Reference dynamic data so unused destructured values stay referenced.
  void worldcup;
  void leagues;

  const entries: SitemapEntry[] = buildSitemapEntries(data);
  return entries.map((e) => ({
    url: e.url,
    lastModified: e.lastModified,
    changeFrequency: e.changeFrequency,
    priority: e.priority,
  }));
}
