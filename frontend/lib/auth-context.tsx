"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { UserMeResponse } from "./types";
import { clearToken, getStoredUser, getToken, setToken, setUser } from "./auth";
import { getMe } from "./api";

interface AuthState {
  user: UserMeResponse | null;
  loading: boolean;
  refresh: () => Promise<void>;
  signOut: () => void;
  setUserLocal: (u: UserMeResponse | null) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export const DEFAULT_ANONYMOUS_USER: UserMeResponse = {
  user_id: "anonymous_admin",
  email: "anonymous@example.com",
  name: "Guest Admin",
  avatar_url: null,
  role: "admin",
  plan_code: "admin",
  subscription_status: "active",
  current_period_end: null,
  usage: {
    prediction: { used_today: 0, limit: 100, remaining: 100 },
    odds_analysis: { used_today: 0, limit: 100, remaining: 100 },
    backtest: { used_today: 0, limit: 100, remaining: 100 }
  },
  needs_disclaimer_ack: false,
  disclaimer_acknowledged_version: null,
  current_disclaimer_version: "1.0",
};

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<UserMeResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refresh = useCallback(async () => {
    if (typeof window === "undefined") {
      setLoading(false);
      return;
    }
    const token = getToken();
    if (!token) {
      setUserState(DEFAULT_ANONYMOUS_USER);
      setUser(DEFAULT_ANONYMOUS_USER);
      setLoading(false);
      return;
    }
    try {
      const me = await getMe();
      setUserState(me);
      setUser(me);
    } catch {
      clearToken();
      setUserState(DEFAULT_ANONYMOUS_USER);
      setUser(DEFAULT_ANONYMOUS_USER);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // 首屏用本地存储的 user（避免闪烁），随后后台拉一次最新
    const stored = getStoredUser();
    if (stored && stored.user_id) {
      setUserState(stored);
    } else {
      setUserState(DEFAULT_ANONYMOUS_USER);
    }
    refresh();
  }, [refresh]);

  const signOut = useCallback(() => {
    clearToken();
    setUserState(DEFAULT_ANONYMOUS_USER);
    setUser(DEFAULT_ANONYMOUS_USER);
  }, []);

  const setUserLocal = useCallback((u: UserMeResponse | null) => {
    setUserState(u || DEFAULT_ANONYMOUS_USER);
    setUser(u || DEFAULT_ANONYMOUS_USER);
  }, []);

  const value = useMemo<AuthState>(
    () => ({ user, loading, refresh, signOut, setUserLocal }),
    [user, loading, refresh, signOut, setUserLocal],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
