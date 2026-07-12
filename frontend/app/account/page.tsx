"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import { ApiError, getUserProfile } from "@/lib/api";
import { AuthGuard } from "@/components/AuthGuard";
import { UsageLimitCard } from "@/components/UsageLimitCard";
import { SubscriptionStatusCard } from "@/components/SubscriptionStatusCard";
import { DisclaimerModal } from "@/components/DisclaimerModal";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";
import type { UserMeResponse } from "@/lib/types";

function fmtPct(n: number) {
  if (!Number.isFinite(n)) return "—";
  return `${(n * 100).toFixed(1)}%`;
}

export default function AccountPage() {
  return (
    <AuthGuard>
      <AccountBody />
    </AuthGuard>
  );
}

function AccountBody() {
  const { user, refresh } = useAuth();
  const [profile, setProfile] = useState<{
    name: string;
    email: string;
    avatar_url: string | null;
    role: UserMeResponse["role"];
    plan_code: string;
    subscription_status: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ackOpen, setAckOpen] = useState(false);

  useEffect(() => {
    if (!user || !user.user_id) return;
    let alive = true;
    (async () => {
      try {
        const p = await getUserProfile();
        if (alive) {
          setProfile({
            name: p.name,
            email: p.email,
            avatar_url: p.avatar_url,
            role: p.role,
            plan_code: p.plan_code,
            subscription_status: p.subscription_status,
          });
        }
      } catch (e) {
        if (alive) setError(e instanceof ApiError ? e.message : "无法读取资料");
      }
    })();
    return () => {
      alive = false;
    };
  }, [user]);

  useEffect(() => {
    if (user?.needs_disclaimer_ack) {
      setAckOpen(true);
    }
  }, [user]);

  if (!user) return null;

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header>
        <h1 className="text-2xl font-semibold text-ink-100">账户中心</h1>
        <p className="mt-1 text-sm text-ink-400">查看资料、订阅状态、每日使用量与免责声明确认状态。</p>
      </header>

      {error ? (
        <div className="card border-rose-500/30 bg-rose-500/5 p-4 text-sm text-rose-300">{error}</div>
      ) : null}

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card border-ink-700/50 bg-ink-850/60 p-5 lg:col-span-2 space-y-3">
          <div className="flex items-center gap-3">
            <div className="h-12 w-12 rounded-full bg-gradient-to-br from-indigo-600 to-fuchsia-600 flex items-center justify-center text-white font-bold text-lg">
              {(profile?.name || user.name || user.email || "?").charAt(0).toUpperCase()}
            </div>
            <div>
              <p className="font-heading text-base font-bold text-ink-100">{profile?.name || user.name || "—"}</p>
              <p className="text-xs text-ink-400">{profile?.email || user.email}</p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs text-ink-300">
            <p>角色：<span className="font-mono text-ink-100">{profile?.role || user.role}</span></p>
            <p>套餐：<span className="font-mono text-ink-100">{profile?.plan_code || user.plan_code}</span></p>
            <p>订阅状态：<span className="font-mono text-ink-100">{profile?.subscription_status || user.subscription_status}</span></p>
            <p>当前版本：<span className="font-mono text-ink-100">{user.current_disclaimer_version}</span></p>
          </div>
          <div className="flex flex-wrap gap-2 pt-2 border-t border-ink-700/40">
            <Link href="/account/history" className="btn-ghost">查看历史</Link>
            <Link href="/account/reports" className="btn-ghost">我的报告</Link>
            <Link href="/pricing" className="btn-ghost">套餐对比</Link>
          </div>
        </div>
        <SubscriptionStatusCard />
      </section>

      <section>
        <h2 className="text-sm font-semibold text-ink-200 mb-2">今日使用量</h2>
        <UsageLimitCard usage={user.usage} />
      </section>

      <section className="card border-ink-700/50 bg-ink-850/40 p-5 space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-ink-200">免责声明确认</h2>
          {user.needs_disclaimer_ack ? (
            <span className="inline-flex items-center gap-1 text-xs text-amber-300">
              <span className="h-2 w-2 rounded-full bg-amber-400 animate-pulse" /> 待确认
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs text-emerald-300">
              已确认 v{user.disclaimer_acknowledged_version || user.current_disclaimer_version}
            </span>
          )}
        </div>
        <p className="text-xs text-ink-400">
          本系统所有结果仅为数据分析参考，不构成投注建议。历史回测表现不代表未来比赛一定命中。
        </p>
        {user.needs_disclaimer_ack ? (
          <button
            type="button"
            onClick={() => setAckOpen(true)}
            className="btn-primary"
          >
            我已理解并同意
          </button>
        ) : null}
      </section>

      <RiskDisclaimer />

      <DisclaimerModal
        open={ackOpen}
        version={user.current_disclaimer_version}
        onClose={async () => {
          setAckOpen(false);
          await refresh();
        }}
      />
    </div>
  );
}