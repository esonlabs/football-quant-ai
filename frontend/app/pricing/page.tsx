"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { ApiError, getPlans } from "@/lib/api";
import type { PlansResponse } from "@/lib/types";
import { PricingCard } from "@/components/PricingCard";
import { EmptyState } from "@/components/EmptyState";
import { RiskDisclaimer } from "@/components/RiskDisclaimer";

export default function PricingPage() {
  const [data, setData] = useState<PlansResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const r = await getPlans();
        if (alive) setData(r);
      } catch (e) {
        if (alive) setError(e instanceof ApiError ? e.message : "无法读取套餐");
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  if (error) {
    return (
      <div className="space-y-4">
        <EmptyState
          title="无法读取套餐"
          description={<p>后端服务异常：{error}。请稍后重试。</p>}
        />
        <RiskDisclaimer />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="card border-ink-700/50 bg-ink-850/40 p-6 flex items-center gap-2 text-ink-300">
        <Loader2 className="h-4 w-4 animate-spin" /> 读取套餐中...
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in-up">
      <header className="space-y-2">
        <h1 className="text-2xl font-semibold text-ink-100">套餐与定价</h1>
        <p className="text-sm text-ink-400 max-w-3xl">
          选择适合你研究节奏的方案。免费用户每日有明确的预测与赔率价值分析次数限制；
          Pro 解锁回测系统、PDF / Markdown 报告导出、更高次数与完整增强数据。
        </p>
        {!data.configured ? (
          <p className="text-xs text-amber-300">
            当前未配置 Creem 支付通道，付费按钮将提示“支付暂未启用”。
          </p>
        ) : null}
      </header>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {data.plans.map((p) => (
          <PricingCard key={p.plan_code} plan={p} />
        ))}
      </div>

      <section className="card border-ink-700/50 bg-ink-850/40 p-5 space-y-2 text-xs text-ink-400 leading-relaxed">
        <p className="text-ink-200 text-sm font-semibold">关于本服务的合规边界</p>
        <p>
          所有套餐下的预测、赔率价值分析、EV、Edge、Kelly、回测结果仅作为数据分析参考，
          不构成投注建议。历史回测表现不代表未来比赛一定命中。
        </p>
        <p>
          本系统不会出现“稳赚”、“必中”、“包红”、“跟单”、“重仓”等诱导性文案。
          任何宣传材料中类似描述均与本系统无关。
        </p>
      </section>

      <RiskDisclaimer />
    </div>
  );
}
