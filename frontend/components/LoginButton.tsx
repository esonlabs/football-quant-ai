"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { getGoogleLoginUrl } from "@/lib/api";
import { ApiError } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { DISCLAIMER_TEXT } from "@/lib/compliance";
import { RiskDisclaimer } from "./RiskDisclaimer";

export function LoginButton() {
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next") || "/account";
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { refresh } = useAuth();

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const r = await getGoogleLoginUrl();
        if (!alive) return;
        setConfigured(!!r.configured && !!r.login_url);
      } catch (e) {
        if (!alive) return;
        setConfigured(false);
        setError(e instanceof ApiError ? e.message : "无法读取登录服务");
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  const onClick = async () => {
    setError(null);
    try {
      const r = await getGoogleLoginUrl();
      if (!r.configured || !r.login_url) {
        setError("登录服务暂未配置。");
        return;
      }
      window.location.href = r.login_url;
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "无法启动 Google 登录");
    }
  };

  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={onClick}
        disabled={configured === false}
        className="btn-primary w-full"
        aria-label="使用 Google 登录"
      >
        {configured === null ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" /> 加载中...
          </>
        ) : configured ? (
          <>
            <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden>
              <path
                fill="#fff"
                d="M21.35 11.1H12v3.2h5.35c-.23 1.55-1.78 4.55-5.35 4.55-3.22 0-5.85-2.67-5.85-5.96S8.78 6.93 12 6.93c1.83 0 3.06.78 3.76 1.45l2.56-2.47C16.96 4.5 14.7 3.5 12 3.5 6.85 3.5 2.7 7.65 2.7 12.8s4.15 9.3 9.3 9.3c5.36 0 8.9-3.76 8.9-9.07 0-.61-.07-1.07-.16-1.93z"
              />
            </svg>
            使用 Google 登录
          </>
        ) : (
          "登录服务暂未配置"
        )}
      </button>
      {error ? (
        <p className="text-xs text-rose-300">{error}</p>
      ) : null}
      <p className="text-[11px] text-ink-500 leading-relaxed">
        登录即表示你已阅读并理解以下声明：{DISCLAIMER_TEXT}
      </p>
      <RiskDisclaimer compact />
      {/* 保留回调后的跳转提示 */}
      <NextAutoRedirect next={next} refresh={refresh} />
    </div>
  );
}

function NextAutoRedirect({ next, refresh }: { next: string; refresh: () => Promise<void> }) {
  const router = useRouter();
  useEffect(() => {
    // 当 URL 携带 ?token= 时，本组件捕获并跳转
    if (typeof window === "undefined") return;
    const url = new URL(window.location.href);
    const token = url.searchParams.get("token");
    if (token) {
      setToken(token);
      url.searchParams.delete("token");
      window.history.replaceState({}, "", url.toString());
      (async () => {
        await refresh();
        router.replace(next);
      })();
    }
  }, [next, refresh, router]);
  return null;
}
