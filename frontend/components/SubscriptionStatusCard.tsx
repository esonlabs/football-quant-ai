"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Crown, Sparkles, ShieldCheck, CalendarClock, X } from "lucide-react";
import { cancelSubscription, getSubscription } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { SubscriptionPublic } from "@/lib/types";

const TONE: Record<string, string> = {
  active: "text-emerald-300 border-emerald-500/30 bg-emerald-500/10",
  trialing: "text-indigo-300 border-indigo-500/30 bg-indigo-500/10",
  past_due: "text-rose-300 border-rose-500/30 bg-rose-500/10",
  cancelled: "text-ink-300 border-ink-700/50 bg-ink-800/30",
  expired: "text-amber-300 border-amber-500/30 bg-amber-500/10",
  none: "text-ink-400 border-ink-700/50 bg-ink-800/30",
};

export function SubscriptionStatusCard() {
  const { user, refresh } = useAuth();
  const [sub, setSub] = useState<SubscriptionPublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user || !user.user_id) {
      setLoading(false);
      return;
    }
    let alive = true;
    (async () => {
      try {
        const r = await getSubscription();
        if (alive) setSub(r);
      } catch {
        if (alive) setSub(null);
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [user]);

  const onCancel = async () => {
    if (!confirm("确认要取消订阅吗？取消后将在当前计费周期结束时停止续费。")) return;
    setCancelling(true);
    setError(null);
    try {
      await cancelSubscription();
      const r = await getSubscription();
      setSub(r);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "取消失败");
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return (
      <div className="card border-ink-700/50 bg-ink-850/40 p-5 text-ink-400 text-sm">读取订阅状态中...</div>
    );
  }

  const planName =
    sub?.plan_code === "pro_monthly"
      ? "Pro Monthly"
      : sub?.plan_code === "pro_yearly"
      ? "Pro Yearly"
      : "免费版";
  const status = sub?.status || "none";
  const tone = TONE[status] || TONE.none;

  return (
    <div className="card border-ink-700/50 bg-ink-850/60 p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-heading text-base font-bold text-ink-100">当前订阅</h3>
        <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${tone}`}>
          <ShieldCheck className="h-3 w-3" /> {status}
        </span>
      </div>
      <p className="text-sm text-ink-300">
        套餐：<span className="font-mono text-ink-100">{planName}</span>
      </p>
      {sub?.current_period_end ? (
        <p className="text-xs text-ink-400 flex items-center gap-1">
          <CalendarClock className="h-3.5 w-3.5" /> 到期时间：{sub.current_period_end}
        </p>
      ) : (
        <p className="text-xs text-ink-500">尚未订阅付费套餐。</p>
      )}
      <div className="flex flex-wrap gap-2 pt-2 border-t border-ink-700/40">
        {sub && sub.status === "active" && !sub.cancel_at_period_end ? (
          <button
            type="button"
            onClick={onCancel}
            disabled={cancelling}
            className="btn-ghost text-rose-300 hover:text-rose-200"
          >
            <X className="h-4 w-4" /> {cancelling ? "处理中..." : "取消订阅"}
          </button>
        ) : null}
        {!sub || sub.status === "none" || sub.status === "expired" || sub.status === "cancelled" ? (
          <Link href="/pricing" className="btn-primary">
            <Sparkles className="h-4 w-4" /> 查看套餐
          </Link>
        ) : null}
        {sub?.cancel_at_period_end ? (
          <span className="inline-flex items-center gap-1 text-xs text-amber-300">
            <Crown className="h-3.5 w-3.5" /> 周期结束后停止续费
          </span>
        ) : null}
      </div>
      {error ? <p className="text-xs text-rose-300">{error}</p> : null}
    </div>
  );
}
