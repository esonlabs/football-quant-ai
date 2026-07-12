import { ProvidersWorkspace } from "@/components/ProvidersWorkspace";

export const dynamic = "force-dynamic";

export default function ProvidersPage() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl font-semibold text-ink-100">数据源管理</h1>
        <p className="mt-1 text-sm text-ink-400">
          注册并管理第三方足球数据 API：API-Football、SportMonks、football-data.org、StatsBomb、manual_csv。
          启用付费 provider 后，系统会按需调用并缓存响应。
        </p>
        <p className="mt-1 text-[11px] text-ink-500">
          本系统不会伪造伤停、阵容、xG 或实时赔率。第三方 API 数据覆盖取决于套餐、授权范围和供应商返回结果。
        </p>
      </header>
      <ProvidersWorkspace />
    </div>
  );
}
