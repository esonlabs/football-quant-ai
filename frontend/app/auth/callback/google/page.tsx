"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2, ShieldAlert } from "lucide-react";
import { googleCallbackPost } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { useAuth } from "@/lib/auth-context";

function GoogleCallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { refresh } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const code = params.get("code");
    const state = params.get("state");
    if (!code) {
      setError("缺少 Google 授权码。");
      return;
    }
    (async () => {
      try {
        const r = await googleCallbackPost(code, state || undefined);
        setToken(r.access_token);
        await refresh();
        const next = params.get("next") || "/account";
        router.replace(next);
      } catch (e) {
        setError(e instanceof Error ? e.message : "登录失败");
      }
    })();
  }, [params, refresh, router]);

  return (
    <div className="min-h-[calc(100vh-200px)] flex items-center justify-center">
      <div className="card max-w-md w-full p-6 sm:p-8 space-y-4 border-ink-700/50 bg-ink-850/60 shadow-glass text-center">
        {error ? (
          <>
            <ShieldAlert className="h-6 w-6 text-rose-400 mx-auto" />
            <h1 className="font-heading text-lg font-bold text-ink-100">登录失败</h1>
            <p className="text-sm text-rose-300">{error}</p>
            <a href="/login" className="btn-primary inline-flex">返回登录</a>
          </>
        ) : (
          <>
            <Loader2 className="h-6 w-6 text-accent-homeGlow animate-spin mx-auto" />
            <h1 className="font-heading text-lg font-bold text-ink-100">正在完成登录...</h1>
            <p className="text-sm text-ink-400">从 Google 接收授权码并完成身份校验，请稍候。</p>
          </>
        )}
      </div>
    </div>
  );
}

export default function GoogleCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-[calc(100vh-200px)] flex items-center justify-center">
          <div className="card max-w-md w-full p-6 sm:p-8 space-y-4 border-ink-700/50 bg-ink-850/60 shadow-glass text-center">
            <Loader2 className="h-6 w-6 text-accent-homeGlow animate-spin mx-auto" />
            <h1 className="font-heading text-lg font-bold text-ink-100">正在完成登录...</h1>
            <p className="text-sm text-ink-400">请稍候。</p>
          </div>
        </div>
      }
    >
      <GoogleCallbackInner />
    </Suspense>
  );
}
