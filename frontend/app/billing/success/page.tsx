"use client";

import Link from "next/link";
import { CheckCircle2, ArrowRight, Loader2 } from "lucide-react";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ApiError, getMe } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";

function BillingSuccessInner() {
  const params = useSearchParams();
  const { refresh } = useAuth();
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        // 刷新当前用户，等待 webhook 同步订阅状态
        await getMe();
        await refresh();
        setNote("订阅状态将通过 Creem Webhook 同步。");
      } catch (e) {
        if (e instanceof ApiError) {
          setNote(e.message);
        }
      }
    })();
  }, [refresh, params]);

  return (
    <div className="space-y-6 max-w-2xl">
      <div className="card border-emerald-500/30 bg-emerald-500/5 p-6 space-y-3">
        <CheckCircle2 className="h-8 w-8 text-emerald-300" />
        <h1 className="font-heading text-2xl font-bold text-ink-100">支付成功</h1>
        <p className="text-sm text-ink-300">
          感谢升级 Pro！Creem 已确认你的付款。订阅状态同步通常在几秒内完成，
          同步完成后 Pro 能力会立即生效。
        </p>
        {note ? <p className="text-xs text-ink-500">{note}</p> : null}
        <div className="flex flex-wrap gap-2 pt-2">
          <Link href="/account" className="btn-primary">
            <ArrowRight className="h-4 w-4" /> 返回账户
          </Link>
          <Link href="/backtest" className="btn-ghost">
            体验 Pro 回测
          </Link>
        </div>
      </div>
      <RiskDisclaimer />
    </div>
  );
}

export default function BillingSuccessPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-6 max-w-2xl">
          <div className="card border-emerald-500/30 bg-emerald-500/5 p-6 space-y-3 text-center">
            <Loader2 className="h-8 w-8 text-emerald-300 animate-spin mx-auto" />
            <h1 className="font-heading text-2xl font-bold text-ink-100">支付成功</h1>
            <p className="text-sm text-ink-300">请稍候...</p>
          </div>
        </div>
      }
    >
      <BillingSuccessInner />
    </Suspense>
  );
}
