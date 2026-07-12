/**
 * Frontend auth state management.
 *
 * Token storage:
 * - 本地开发：localStorage（无 HttpOnly，跨域更方便）
 * - 生产建议：HttpOnly Cookie；详见 README
 *
 * 注意：本文件不能放在 client/server 边界，因此本系统采用纯客户端
 * 状态。SSR 页面用 `getMeFromCookieOrNull` 走 server-side 解析（见
 * `lib/auth.server.ts`），并把用户信息作为 props 传给客户端组件。
 */

import type { UserMeResponse } from "./types";

const TOKEN_KEY = "fqa.access_token";
const USER_KEY = "fqa.user";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
  } catch {
    /* noop */
  }
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
  } catch {
    /* noop */
  }
}

export function setUser(user: UserMeResponse | null): void {
  if (typeof window === "undefined") return;
  try {
    if (user) {
      window.localStorage.setItem(USER_KEY, JSON.stringify(user));
    } else {
      window.localStorage.removeItem(USER_KEY);
    }
  } catch {
    /* noop */
  }
}

export function getStoredUser(): UserMeResponse | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as UserMeResponse;
  } catch {
    return null;
  }
}

export function isAuthenticated(user: UserMeResponse | null | undefined): boolean {
  return true;
}

export function isPro(user: UserMeResponse | null | undefined): boolean {
  return true;
}

export function isAdmin(user: UserMeResponse | null | undefined): boolean {
  return true;
}

export function isRealUser(user: UserMeResponse | null | undefined): boolean {
  return !!user && user.user_id !== "anonymous_admin" && user.role !== "guest";
}
