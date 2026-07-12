/**
 * Thin wrapper around the FastAPI backend.
 *
 * All requests are made on the server side (Next.js Route Handlers or
 * React Server Components) by default. The browser never sees
 * cross-origin responses; we proxy through `getApiBase()`.
 *
 * No mock data, no in-memory fallbacks. If the backend is unreachable
 * we throw an ApiError so the caller can render a clear empty/error
 * state.
 */

import type {
  BacktestCalibrationResponse,
  BacktestComparisonResponse,
  BacktestHealthResponse,
  BacktestMetric,
  BacktestMetricsResponse,
  BacktestPrediction,
  BacktestPredictionsResponse,
  BacktestReportResponse,
  BacktestRunInfo,
  BacktestRunRequest,
  BacktestRunResponse,
  BacktestRunsListResponse,
  BillingHistoryResponse,
  CheckoutResponse,
  Competition,
  CoverageResponse,
  EnrichmentReportResponse,
  EnrichmentSyncRequest,
  EnrichmentSyncResponse,
  GoogleCallbackRequest,
  GoogleCallbackResponse,
  GoogleLoginResponse,
  HealthResponse,
  InjuriesResponse,
  LineupsResponse,
  LiveOddsEnrichmentResponse,
  MatchEnrichment,
  MatchItem,
  MatchListParams,
  MatchListResponse,
  OddsAnalyzeRequest,
  OddsAnalyzeResponse,
  OddsHealthResponse,
  OddsProviderId,
  PlansResponse,
  PredictionHistoryListResponse,
  PredictionHistoryDetail,
  PredictionRequest,
  PredictionResponse,
  ProviderHealthResponse,
  ProviderTestRequest,
  ProviderTestResponse,
  ProvidersResponse,
  ReportExportRequest,
  ReportExportResponse,
  ReportShareResponse,
  SubscriptionPublic,
  Team,
  MatchOddsResponse,
  UserMeResponse,
  ValueReportResponse,
  XGResponse,
  DisclaimerStatus,
  AdminOverview,
  AdminUserList,
  AdminUser,
  AdminSubscriptionList,
  AdminUsage,
  AdminBillingEventList,
  AdminProviderCostList,
  AdminSystemHealth,
  AdminAuditLogList,
  OddsAnalysisHistoryList,
  BacktestHistoryList,
  ExportedReportList,
  PredictV2Request,
  PredictV2Response,
  BatchPredictV2Response,
  CacheStats,
  CacheClearResponse,
  DataProvidersResponse,
  SeoLeagueList,
  SeoTeamList,
  SeoTeamDetail,
  SeoCompareResult,
  SeoMatchPreview,
  SeoMatchList,
  SeoWorldcupList,
  SeoGlossaryList,
  SeoGuideList,
} from "./types";
import { getToken } from "./auth";

export class ApiError extends Error {
  status: number;
  detail?: unknown;
  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function getApiBase(): string {
  // In the browser, process.env.NEXT_PUBLIC_* is inlined at build
  // time. In Node (server components), it's available at runtime.
  const base = process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";
  // Strip trailing slash so url-joining is predictable.
  return base.replace(/\/+$/, "");
}

async function request<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 15000,
): Promise<T> {
  const url = `${getApiBase()}${path}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers,
      cache: "no-store",
    });
  } catch (err) {
    clearTimeout(timer);
    const msg =
      err instanceof Error && err.name === "AbortError"
        ? `请求 ${path} 超时`
        : `无法连接到后端服务（${url}）`;
    throw new ApiError(msg, 0);
  }
  clearTimeout(timer);

  const text = await res.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      // Non-JSON body
      payload = text;
    }
  }
  if (!res.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail: unknown }).detail
        : payload;
    const msg =
      typeof detail === "string"
        ? detail
        : `请求失败 (${res.status})`;
    throw new ApiError(msg, res.status, detail);
  }
  return payload as T;
}

function qs(params: Record<string, unknown>): string {
  const entries: string[] = [];
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    entries.push(
      `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`,
    );
  }
  return entries.length ? `?${entries.join("&")}` : "";
}

export async function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export async function getCompetitions(): Promise<Competition[]> {
  return request<Competition[]>("/api/competitions");
}

export async function getTeams(params: {
  competition?: string;
  season?: string;
  search?: string;
  limit?: number;
} = {}): Promise<Team[]> {
  return request<Team[]>(`/api/teams${qs(params)}`);
}

export async function getMatches(
  params: MatchListParams = {},
): Promise<MatchListResponse> {
  return request<MatchListResponse>(`/api/matches${qs(params)}`);
}

export async function getCoverage(): Promise<CoverageResponse> {
  return request<CoverageResponse>("/api/coverage");
}

export async function predictMatch(
  payload: PredictionRequest,
): Promise<PredictionResponse> {
  return request<PredictionResponse>("/api/predict", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// ---------------------------------------------------------------------------
// Phase 10: v2 预测 API 客户端(基于持久化 model_state,带 cache + 温度校准)
// ---------------------------------------------------------------------------
export async function predictV2(payload: PredictV2Request): Promise<PredictV2Response> {
  return request<PredictV2Response>("/api/predict_v2", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function predictV2Batch(matches: PredictV2Request[]): Promise<BatchPredictV2Response> {
  return request<BatchPredictV2Response>("/api/predict_v2/batch", {
    method: "POST",
    body: JSON.stringify({ matches }),
  });
}

export async function getCacheStats(): Promise<CacheStats> {
  return request<CacheStats>("/api/admin/cache/stats");
}

export async function clearCache(olderThanDays?: number): Promise<CacheClearResponse> {
  const qs = olderThanDays !== undefined ? `?older_than_days=${olderThanDays}` : "";
  return request<CacheClearResponse>(`/api/admin/cache/clear${qs}`, {
    method: "POST",
  });
}

// Helper used by the matches page: re-fetch all rows for a query by
// paginating. Kept client-side because the API exposes a small
// per-page window; we only call this when the user explicitly wants
// to export the full set.
export async function getAllMatches(
  baseParams: MatchListParams,
  maxRows = 2000,
): Promise<MatchItem[]> {
  const PAGE = 200;
  const all: MatchItem[] = [];
  let offset = 0;
  while (all.length < maxRows) {
    const page = await getMatches({ ...baseParams, limit: PAGE, offset });
    all.push(...page.items);
    if (page.items.length < PAGE) break;
    offset += PAGE;
  }
  return all;
}

// ---------------------------------------------------------------------------
// 第五阶段：回测 API
// ---------------------------------------------------------------------------
export async function getBacktestHealth(): Promise<BacktestHealthResponse> {
  return request<BacktestHealthResponse>("/api/backtest/health");
}

export async function getBacktestRuns(limit = 50): Promise<BacktestRunsListResponse> {
  return request<BacktestRunsListResponse>(`/api/backtest/runs${qs({ limit })}`);
}

export async function runBacktest(payload: BacktestRunRequest): Promise<BacktestRunResponse> {
  return request<BacktestRunResponse>("/api/backtest/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getBacktestRun(runId: string): Promise<BacktestRunInfo> {
  return request<BacktestRunInfo>(`/api/backtest/${encodeURIComponent(runId)}`);
}

export async function getBacktestMetrics(runId: string): Promise<BacktestMetricsResponse> {
  return request<BacktestMetricsResponse>(
    `/api/backtest/${encodeURIComponent(runId)}/metrics`,
  );
}

export async function getBacktestPredictions(
  runId: string,
  params: {
    model_name?: string;
    season?: string;
    team?: string;
    only_wrong?: boolean;
    limit?: number;
    offset?: number;
  } = {},
): Promise<BacktestPredictionsResponse> {
  return request<BacktestPredictionsResponse>(
    `/api/backtest/${encodeURIComponent(runId)}/predictions${qs(params as Record<string, unknown>)}`,
  );
}

export async function getBacktestReport(runId: string): Promise<BacktestReportResponse> {
  return request<BacktestReportResponse>(
    `/api/backtest/${encodeURIComponent(runId)}/report`,
  );
}

export async function getBacktestCalibration(
  runId: string,
): Promise<BacktestCalibrationResponse> {
  return request<BacktestCalibrationResponse>(
    `/api/backtest/${encodeURIComponent(runId)}/calibration`,
  );
}

export async function getBacktestComparison(
  runId: string,
): Promise<BacktestComparisonResponse> {
  return request<BacktestComparisonResponse>(
    `/api/backtest/${encodeURIComponent(runId)}/comparison`,
  );
}

// ---------------------------------------------------------------------------
// 第六阶段：赔率 API
// ---------------------------------------------------------------------------
export async function getOddsHealth(): Promise<OddsHealthResponse> {
  return request<OddsHealthResponse>("/api/odds/health");
}

export async function getOddsProviders(): Promise<ProvidersResponse> {
  return request<ProvidersResponse>("/api/odds/providers");
}

export async function getMatchOdds(params: {
  competition: string;
  home_team: string;
  away_team: string;
  match_date?: string;
  odds_provider?: OddsProviderId | string;
}): Promise<MatchOddsResponse> {
  return request<MatchOddsResponse>(`/api/odds/match${qs(params as Record<string, unknown>)}`);
}

export async function analyzeOddsValue(
  payload: OddsAnalyzeRequest,
): Promise<OddsAnalyzeResponse> {
  return request<OddsAnalyzeResponse>("/api/odds/analyze", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getValueReport(): Promise<ValueReportResponse> {
  return request<ValueReportResponse>("/api/odds/report");
}

// ---------------------------------------------------------------------------
// 第七阶段：Provider + 增强数据
// ---------------------------------------------------------------------------
export async function getProviders(): Promise<DataProvidersResponse> {
  return request<DataProvidersResponse>("/api/providers");
}
export async function getProviderHealth(): Promise<ProviderHealthResponse> {
  return request<ProviderHealthResponse>("/api/providers/health");
}
export async function testProvider(req: ProviderTestRequest): Promise<ProviderTestResponse> {
  return request<ProviderTestResponse>("/api/providers/test", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
export async function syncEnrichment(req: EnrichmentSyncRequest): Promise<EnrichmentSyncResponse> {
  return request<EnrichmentSyncResponse>("/api/enrichment/sync", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
export async function getMatchEnrichment(params: {
  competition: string;
  home_team: string;
  away_team: string;
  match_date?: string;
  refresh?: boolean;
}): Promise<MatchEnrichment> {
  return request<MatchEnrichment>(`/api/enrichment/match${qs(params as Record<string, unknown>)}`);
}
export async function getEnrichmentInjuries(params: {
  team?: string;
  competition?: string;
  season?: string;
  match_date?: string;
  limit?: number;
} = {}): Promise<InjuriesResponse> {
  return request<InjuriesResponse>(`/api/enrichment/injuries${qs(params as Record<string, unknown>)}`);
}
export async function getEnrichmentLineups(params: {
  home_team: string;
  away_team: string;
  provider_match_id?: string;
}): Promise<LineupsResponse> {
  return request<LineupsResponse>(`/api/enrichment/lineups${qs(params as Record<string, unknown>)}`);
}
export async function getEnrichmentOdds(params: {
  competition?: string;
  season?: string;
  match_date?: string;
  provider_match_id?: string;
  freshness_minutes?: number;
} = {}): Promise<LiveOddsEnrichmentResponse> {
  return request<LiveOddsEnrichmentResponse>(`/api/enrichment/odds${qs(params as Record<string, unknown>)}`);
}
export async function getEnrichmentXG(params: { home_team: string; away_team: string }): Promise<XGResponse> {
  return request<XGResponse>(`/api/enrichment/xg${qs(params as Record<string, unknown>)}`);
}
export async function getEnrichmentReport(): Promise<EnrichmentReportResponse> {
  return request<EnrichmentReportResponse>("/api/enrichment/report");
}

// ---------------------------------------------------------------------------
// 第八阶段：认证 / 计费 / 用户 / 报告 / 管理后台
// ---------------------------------------------------------------------------

// Auth
export async function getGoogleLoginUrl(): Promise<GoogleLoginResponse> {
  return request<GoogleLoginResponse>("/api/auth/google/login");
}
export async function googleCallbackPost(code: string, state?: string): Promise<GoogleCallbackResponse> {
  const body: GoogleCallbackRequest = { code, state };
  return request<GoogleCallbackResponse>("/api/auth/google/callback", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
export async function getMe(): Promise<UserMeResponse> {
  return request<UserMeResponse>("/api/auth/me");
}
export async function logout(): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>("/api/auth/logout", { method: "POST" });
}
export async function refreshToken(): Promise<{ access_token: string; token_type: string }> {
  return request<{ access_token: string; token_type: string }>("/api/auth/refresh", {
    method: "POST",
  });
}
export async function ackDisclaimer(version = "v1.0"): Promise<DisclaimerStatus> {
  return request<DisclaimerStatus>("/api/auth/disclaimer/ack", {
    method: "POST",
    body: JSON.stringify({ disclaimer_version: version }),
  });
}
export async function getDisclaimerStatus(): Promise<DisclaimerStatus> {
  return request<DisclaimerStatus>("/api/auth/disclaimer/status");
}

// Billing
export async function getPlans(): Promise<PlansResponse> {
  return request<PlansResponse>("/api/billing/plans");
}
export async function createCheckout(
  planCode: string,
  successUrl?: string,
  cancelUrl?: string,
): Promise<CheckoutResponse> {
  return request<CheckoutResponse>("/api/billing/checkout", {
    method: "POST",
    body: JSON.stringify({
      plan_code: planCode,
      success_url: successUrl,
      cancel_url: cancelUrl,
    }),
  });
}
export async function getSubscription(): Promise<SubscriptionPublic | null> {
  return request<SubscriptionPublic | null>("/api/billing/subscription");
}
export async function cancelSubscription(): Promise<SubscriptionPublic> {
  return request<SubscriptionPublic>("/api/billing/cancel", { method: "POST" });
}
export async function getBillingHistory(limit = 50, offset = 0): Promise<BillingHistoryResponse> {
  return request<BillingHistoryResponse>(`/api/billing/history${qs({ limit, offset })}`);
}

// User
export async function getUserProfile() {
  return request<{
    user_id: string;
    email: string;
    name: string;
    avatar_url: string | null;
    role: UserMeResponse["role"];
    plan_code: string;
    subscription_status: UserMeResponse["subscription_status"];
    current_period_end: string | null;
    created_at: string | null;
    last_login_at: string | null;
  }>("/api/user/profile");
}
export async function updateUserProfile(payload: { name?: string; avatar_url?: string }) {
  return request<unknown>("/api/user/profile", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
export async function getUserUsage() {
  return request<UserMeResponse["usage"]>("/api/user/usage");
}
export async function getUserPredictions(params: { limit?: number; offset?: number } = {}): Promise<PredictionHistoryListResponse> {
  return request<PredictionHistoryListResponse>(`/api/user/predictions${qs(params)}`);
}
export async function getUserPrediction(historyId: string): Promise<PredictionHistoryDetail> {
  return request<PredictionHistoryDetail>(`/api/user/predictions/${encodeURIComponent(historyId)}`);
}
export async function getUserOddsAnalyses(params: { limit?: number; offset?: number } = {}): Promise<OddsAnalysisHistoryList> {
  return request<OddsAnalysisHistoryList>(`/api/user/odds-analyses${qs(params)}`);
}
export async function getUserBacktests(params: { limit?: number; offset?: number } = {}): Promise<BacktestHistoryList> {
  return request<BacktestHistoryList>(`/api/user/backtests${qs(params)}`);
}
export async function getUserReports(params: { limit?: number; offset?: number } = {}): Promise<ExportedReportList> {
  return request<ExportedReportList>(`/api/user/reports${qs(params)}`);
}
export async function deleteUserReport(reportId: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(`/api/reports/${encodeURIComponent(reportId)}`, {
    method: "DELETE",
  });
}

// Reports
export async function exportReport(req: ReportExportRequest): Promise<ReportExportResponse> {
  return request<ReportExportResponse>("/api/reports/export", {
    method: "POST",
    body: JSON.stringify(req),
  });
}
export async function shareReport(reportId: string, isPublic: boolean): Promise<ReportShareResponse> {
  return request<ReportShareResponse>(`/api/reports/${encodeURIComponent(reportId)}/share`, {
    method: "POST",
    body: JSON.stringify({ is_public: isPublic }),
  });
}

// Admin
export async function getAdminOverview(): Promise<AdminOverview> {
  return request<AdminOverview>("/api/admin/overview");
}
export async function getAdminUsers(params: { role?: string; plan_code?: string; search?: string; limit?: number; offset?: number } = {}): Promise<AdminUserList> {
  return request<AdminUserList>(`/api/admin/users${qs(params)}`);
}
export async function getAdminUser(userId: string): Promise<AdminUser> {
  return request<AdminUser>(`/api/admin/users/${encodeURIComponent(userId)}`);
}
export async function updateAdminUser(userId: string, payload: { role?: string; plan_code?: string; status?: string }): Promise<AdminUser> {
  return request<AdminUser>(`/api/admin/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
export async function getAdminSubscriptions(params: { limit?: number; offset?: number } = {}): Promise<AdminSubscriptionList> {
  return request<AdminSubscriptionList>(`/api/admin/subscriptions${qs(params)}`);
}
export async function getAdminUsage(): Promise<AdminUsage> {
  return request<AdminUsage>("/api/admin/usage");
}
export async function getAdminBillingEvents(params: { limit?: number; offset?: number } = {}): Promise<AdminBillingEventList> {
  return request<AdminBillingEventList>(`/api/admin/billing-events${qs(params)}`);
}
export async function getAdminProviderCosts(): Promise<AdminProviderCostList> {
  return request<AdminProviderCostList>("/api/admin/provider-costs");
}
export async function getAdminSystemHealth(): Promise<AdminSystemHealth> {
  return request<AdminSystemHealth>("/api/admin/system-health");
}
export async function getAdminAuditLogs(params: { limit?: number; offset?: number } = {}): Promise<AdminAuditLogList> {
  return request<AdminAuditLogList>(`/api/admin/audit-logs${qs(params)}`);
}

// ---------------------------------------------------------------------------
// 第九阶段：SEO 公开数据接口
// ---------------------------------------------------------------------------
//
// 这些接口不要求登录,只返回公开聚合数据(联赛/球队/比赛/术语/指南)。
// 数据不足时返回 empty state,严禁伪造。

export async function getSeoLeagues(): Promise<SeoLeagueList> {
  return request<SeoLeagueList>("/api/seo/leagues");
}
export async function getSeoTeams(params: {
  competition?: string;
  search?: string;
  limit?: number;
} = {}): Promise<SeoTeamList> {
  return request<SeoTeamList>(`/api/seo/teams${qs(params)}`);
}
export async function getSeoTeam(teamSlug: string): Promise<SeoTeamDetail> {
  return request<SeoTeamDetail>(
    `/api/seo/team/${encodeURIComponent(teamSlug)}`,
  );
}
export async function getSeoCompare(
  homeSlug: string,
  awaySlug: string,
): Promise<SeoCompareResult> {
  return request<SeoCompareResult>(
    `/api/seo/compare${qs({ home: homeSlug, away: awaySlug })}`,
  );
}
export async function getSeoMatchPreview(matchSlug: string): Promise<SeoMatchPreview> {
  return request<SeoMatchPreview>(
    `/api/seo/match-preview${qs({ match: matchSlug })}`,
  );
}
export async function getSeoMatches(params: {
  competition?: string;
  limit?: number;
} = {}): Promise<SeoMatchList> {
  return request<SeoMatchList>(`/api/seo/match-preview/list${qs(params)}`);
}
export async function getSeoWorldcup(): Promise<SeoWorldcupList> {
  return request<SeoWorldcupList>("/api/seo/worldcup");
}
export async function getSeoGlossary(): Promise<SeoGlossaryList> {
  return request<SeoGlossaryList>("/api/seo/glossary");
}
export async function getSeoGuides(): Promise<SeoGuideList> {
  return request<SeoGuideList>("/api/seo/guides");
}
