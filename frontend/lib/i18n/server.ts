/**
 * Server-safe dict exports.
 *
 * The `LanguageProvider` is a client component; importing its `DICTS`
 * from a server component (e.g. `app/layout.tsx`'s `generateMetadata`)
 * is forbidden because Next.js cannot introspect a client module from
 * a server module. So we re-export the static dicts here for server
 * callers.
 */

import { en } from "./en";
import { zh } from "./zh";
import type { Dict, Locale } from "./_types";

export const DICTS: Record<Locale, Dict> = { en, zh };

export function getDict(locale: Locale): Dict {
  return DICTS[locale] ?? en;
}
