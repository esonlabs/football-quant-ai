"use client";

import Link from "next/link";
import { XCircle, ArrowLeft } from "lucide-react";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";

export default function BillingCancelPage() {
  return (
    <div className="space-y-6 max-w-2xl">
      <div className="card border-ink-700/50 bg-ink-850/40 p-6 space-y-3">
        <XCircle className="h-8 w-8 text-ink-300" />
        <h1 className="font-heading text-2xl font-bold text-ink-100">支付已取消</h1>
        <p className="text-sm text-ink-300">
          你已退出支付流程。本次未产生任何订阅与扣款。
        </p>
        <div className="flex flex-wrap gap-2 pt-2">
          <Link href="/pricing" className="btn-primary">
            <ArrowLeft className="h-4 w-4" /> 回到套餐
          </Link>
          <Link href="/account" className="btn-ghost">
            返回账户
          </Link>
        </div>
      </div>
      <RiskDisclaimer />
    </div>
  );
}
