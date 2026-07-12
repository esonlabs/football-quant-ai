"use client";

/**
 * 语言上下文
 *
 * - 维护当前 locale（"en" | "zh"），持久化到 localStorage 和 cookie
 * - 暴露 t() 函数：基于键路径（如 "nav.home"）取出当前语言的字符串
 * - 暴露 setLocale() / toggleLocale() 用于切换语言
 * - 通过 Dict 类型在编译期强制中英两份字典结构一致
 *
 * 用法：
 *   const { t, locale, setLocale } = useLanguage();
 *   <h1>{t("home.title")}</h1>
 *   <p>{t("predict.backendDownDesc", { message: "..." })}</p>
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { en } from "./en";
import { zh } from "./zh";
import type { Dict, Locale } from "./_types";

const STORAGE_KEY = "fqa.locale";
const COOKIE_KEY = "fqa.locale";
const DEFAULT_LOCALE: Locale = "en";

const DICTS: Record<Locale, Dict> = { en, zh };

export const SUPPORTED_LOCALES: Locale[] = ["en", "zh"];

interface LanguageContextValue {
  locale: Locale;
  setLocale: (next: Locale) => void;
  toggleLocale: () => void;
  /** Translate by dot-path. Returns the raw key if missing (dev convenience). */
  t: (key: string, vars?: Record<string, string | number>) => string;
  /**
   * Look up a translation node by dot-path and return its raw value.
   * Use this for arrays (e.g. marquee items) or nested objects (e.g.
   * `homeView.cityNames.mex`). Falls back to the English dict, then
   * the original key. Returned values are NOT string-interpolated.
   */
  tRaw: (key: string) => unknown;
  dict: Dict;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

function isLocale(value: unknown): value is Locale {
  return value === "en" || value === "zh";
}

function readBrowserLocale(): Locale {
  if (typeof window === "undefined") return DEFAULT_LOCALE;
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (isLocale(stored)) return stored;
  } catch {
    // localStorage might be unavailable in private mode — fall through.
  }
  // Cookie may have been set by SSR — try to read it.
  if (typeof document !== "undefined") {
    const match = document.cookie.match(/(?:^|;\s*)fqa\.locale=([^;]+)/);
    if (match && isLocale(decodeURIComponent(match[1]))) {
      return decodeURIComponent(match[1]) as Locale;
    }
  }
  const nav = typeof navigator !== "undefined" ? navigator.language : "";
  if (nav.toLowerCase().startsWith("zh")) return "zh";
  return DEFAULT_LOCALE;
}

function applyDocumentLang(locale: Locale): void {
  if (typeof document === "undefined") return;
  document.documentElement.lang = locale === "zh" ? "zh-CN" : "en";
}

function lookup(dict: Dict, key: string): string | undefined {
  const parts = key.split(".");
  let cursor: unknown = dict;
  for (const part of parts) {
    if (cursor && typeof cursor === "object" && part in (cursor as Record<string, unknown>)) {
      cursor = (cursor as Record<string, unknown>)[part];
    } else {
      return undefined;
    }
  }
  return typeof cursor === "string" ? cursor : undefined;
}

/**
 * Like `lookup` but returns the raw value (string, array, or nested object)
 * — used when callers need the underlying translation structure (arrays of
 * marquee items, nested city name maps, etc.) rather than a single string.
 */
function lookupRaw(dict: Dict, key: string): unknown {
  const parts = key.split(".");
  let cursor: unknown = dict;
  for (const part of parts) {
    if (cursor && typeof cursor === "object" && part in (cursor as Record<string, unknown>)) {
      cursor = (cursor as Record<string, unknown>)[part];
    } else {
      return undefined;
    }
  }
  return cursor;
}

function interpolate(template: string, vars?: Record<string, string | number>): string {
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (_, name) => {
    if (Object.prototype.hasOwnProperty.call(vars, name)) {
      return String(vars[name]);
    }
    return `{${name}}`;
  });
}

interface LanguageProviderProps {
  children: ReactNode;
  initialLocale?: Locale;
}

export function LanguageProvider({ children, initialLocale }: LanguageProviderProps) {
  // Start with the locale chosen by SSR (cookie / env), so the first render
  // is already in the user's language. The browser may override on mount
  // if the localStorage value is more recent.
  const [locale, setLocaleState] = useState<Locale>(initialLocale ?? DEFAULT_LOCALE);

  useEffect(() => {
    const browser = readBrowserLocale();
    if (browser !== locale) {
      setLocaleState(browser);
      applyDocumentLang(browser);
    } else {
      applyDocumentLang(browser);
    }
    // We intentionally only run this on mount; subsequent changes go
    // through setLocale() which already persists.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    if (typeof window !== "undefined") {
      try {
        window.localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // ignore quota / private-mode errors
      }
      // Also write a cookie so SSR can pick the same locale on the next nav.
      // 1 year, lax path, accessible to server components via cookies().
      document.cookie = `${COOKIE_KEY}=${encodeURIComponent(next)}; Path=/; Max-Age=31536000; SameSite=Lax`;
    }
    applyDocumentLang(next);
  }, []);

  const toggleLocale = useCallback(() => {
    setLocale(locale === "en" ? "zh" : "en");
  }, [locale, setLocale]);

  const value = useMemo<LanguageContextValue>(() => {
    const dict = DICTS[locale];
    const t = (key: string, vars?: Record<string, string | number>) => {
      const raw = lookup(dict, key) ?? lookup(DICTS.en, key) ?? key;
      return interpolate(raw, vars);
    };
    const tRaw = (key: string) => {
      const v = lookupRaw(dict, key);
      return v !== undefined ? v : lookupRaw(DICTS.en, key);
    };
    return { locale, setLocale, toggleLocale, t, tRaw, dict };
  }, [locale, setLocale, toggleLocale]);

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    // Allow `useLanguage` to be called outside the provider during SSR —
    // fall back to English so rendering never throws.
    const dict = DICTS[DEFAULT_LOCALE];
    const t = (key: string, vars?: Record<string, string | number>) => {
      const raw = lookup(dict, key) ?? lookup(DICTS.en, key) ?? key;
      return interpolate(raw, vars);
    };
    const tRaw = (key: string) => {
      const v = lookupRaw(dict, key);
      return v !== undefined ? v : lookupRaw(DICTS.en, key);
    };
    return {
      locale: DEFAULT_LOCALE,
      setLocale: () => undefined,
      toggleLocale: () => undefined,
      t,
      tRaw,
      dict,
    };
  }
  return ctx;
}

export { DICTS };
export type { Locale, Dict };
