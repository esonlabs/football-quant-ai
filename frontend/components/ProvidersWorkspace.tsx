"use client";

/**
 * 数据源管理页工作区（Phase 7）。
 */
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, PlugZap, RefreshCw } from "lucide-react";
import {
  ApiError,
  getProviderHealth,
  getProviders,
  testProvider,
} from "@/lib/api";
import type {
  ProviderHealthEntry,
  ProviderInfo,
  ProviderTestResponse,
  DataProvidersResponse,
} from "@/lib/types";
import { ProviderStatusCard } from "@/components/ProviderStatusCard";
import { ProviderHealthTable } from "@/components/ProviderHealthTable";
import { EmptyState } from "@/components/EmptyState";
import { LoadingState } from "@/components/LoadingState";

export function ProvidersWorkspace() {
  const [providers, setProviders] = useState<DataProvidersResponse | null>(null);
  const [health, setHealth] = useState<ProviderHealthEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [testing, setTesting] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<Record<string, ProviderTestResponse>>({});

  const loadAll = useCallback(async () => {
    setError(null);
    try {
      const [list, h] = await Promise.all([getProviders(), getProviderHealth()]);
      setProviders(list);
      setHealth(h.providers);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "无法加载数据源列表");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleTest = useCallback(async (p: ProviderInfo) => {
    setTesting(p.provider);
    setTestResults((cur) => ({ ...cur, [p.provider]: {
      provider: p.provider,
      configured: p.configured,
      enabled: p.enabled,
      success: false,
      message: "测试中…",
    } as ProviderTestResponse }));
    try {
      const r = await testProvider({ provider: p.provider });
      setTestResults((cur) => ({ ...cur, [p.provider]: r }));
    } catch (e) {
      setTestResults((cur) => ({
        ...cur,
        [p.provider]: {
          provider: p.provider,
          configured: p.configured,
          enabled: p.enabled,
          success: false,
          message: e instanceof ApiError ? e.message : "测试失败",
        },
      }));
    } finally {
      setTesting(null);
    }
  }, []);

  if (error) {
    return (
      <div className="card border-rose-500/30 bg-rose-500/5 p-5 text-sm text-rose-300 flex items-start gap-2">
        <AlertCircle className="h-4 w-4 mt-0.5" aria-hidden />
        <div>
          <p className="font-semibold">无法加载数据源</p>
          <p className="mt-1 text-[12px]">{error}</p>
        </div>
      </div>
    );
  }
  if (!providers) {
    return (
      <div className="card border-ink-700/60 bg-ink-850/50 px-4 py-3">
        <LoadingState label="正在加载数据源..." />
      </div>
    );
  }
  return (
    <div className="space-y-5">
      {providers.free_mode_only ? (
        <div className="card border-amber-500/30 bg-amber-500/5 px-4 py-3 text-[11.5px] text-amber-200/85">
          <p className="font-semibold">当前处于免费公开数据模式</p>
          <p className="mt-1 text-amber-200/75">
            未配置 API Key 或 ENABLE_PAID_PROVIDERS=false。系统不会伪造伤停、阵容、xG 或实时赔率。
          </p>
        </div>
      ) : null}
      <section>
        <div className="mb-2 flex items-center justify-between gap-2">
          <h2 className="font-heading text-base font-bold text-ink-100 flex items-center gap-2">
            <PlugZap className="h-4 w-4 text-accent-homeGlow" /> 数据源列表
          </h2>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="btn-secondary inline-flex items-center gap-1.5 text-[11px]"
          >
            <RefreshCw className="h-3 w-3" /> 刷新
          </button>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {providers.providers.map((p) => (
            <ProviderStatusCard
              key={p.provider}
              provider={p}
              busy={testing === p.provider}
              onTest={() => void handleTest(p)}
            />
          ))}
        </div>
        {Object.keys(testResults).length > 0 ? (
          <div className="mt-3 space-y-1.5">
            {Object.entries(testResults).map(([k, r]) => (
              <div
                key={k}
                className={[
                  "rounded-md border px-3 py-2 text-[11.5px]",
                  r.success
                    ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-200/85"
                    : "border-rose-500/30 bg-rose-500/5 text-rose-200/85",
                ].join(" ")}
              >
                <span className="font-semibold">{k}</span>: {r.message}
                {typeof r.elapsed_ms === "number" ? ` (${r.elapsed_ms.toFixed(0)}ms)` : ""}
              </div>
            ))}
          </div>
        ) : null}
      </section>
      <ProviderHealthTable entries={health} />
      <EmptyState
        icon={<PlugZap className="h-5 w-5" aria-hidden />}
        title="如何使用数据源"
        description={
          <ul className="text-left text-[12px] text-ink-400 leading-relaxed list-disc pl-5">
            <li>在 <code className="text-ink-200">.env</code> 中填入对应 provider 的 API Key。</li>
            <li>需要付费 provider 时，设置 <code className="text-ink-200">ENABLE_PAID_PROVIDERS=true</code>。</li>
            <li>缓存时间由 <code className="text-ink-200">API_CACHE_TTL_SECONDS</code> 控制。</li>
            <li>每日调用上限由 <code className="text-ink-200">API_DAILY_CALL_LIMIT</code> 控制。</li>
            <li>所有增强数据仅作为数据分析参考，**不构成投注建议**。</li>
          </ul>
        }
      />
    </div>
  );
}
