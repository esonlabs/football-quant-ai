/**
 * TypeScript types mirroring the FastAPI Pydantic schemas.
 * Keep in sync with backend/app/schemas/*.py.
 *
 * All amounts (probabilities) are 0..1 floats.
 * Optional fields are null when the source data doesn't have them.
 */

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  database_connected: boolean;
  warning?: string;
}

export interface Competition {
  competition: string;
  country: string | null;
  match_count: number;
  season_count: number;
}

export interface Team {
  team: string;
  competition: string | null;
  match_count: number;
}

export interface MatchItem {
  id: number | null;
  competition: string | null;
  season: string | null;
  tournament_year: number | null;
  match_date: string | null;
  round: string | null;
  home_team: string | null;
  away_team: string | null;
  home_score: number | null;
  away_score: number | null;
  full_time_result: string | null;
  half_time_home_score: number | null;
  half_time_away_score: number | null;
  home_shots: number | null;
  away_shots: number | null;
  home_corners: number | null;
  away_corners: number | null;
  home_odds: number | null;
  draw_odds: number | null;
  away_odds: number | null;
  stadium: string | null;
  city: string | null;
  country: string | null;
  source: string | null;
  data_quality: string | null;
}

export interface MatchListResponse {
  items: MatchItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface CoverageSummary {
  has_worldcup_data: boolean;
  has_league_data: boolean;
  has_odds: boolean;
  has_xg: boolean;
  has_injuries: boolean;
  has_lineups: boolean;
}

export interface CoverageResponse {
  report_markdown: string;
  summary: CoverageSummary;
}

export interface ScoreProbability {
  score: string; // e.g. "1-0"
  probability: number; // 0..1
}

export interface ModelOutcomeProb {
  home_win: number;
  draw: number;
  away_win: number;
}

export type ConfidenceLevel = "low" | "medium" | "high";

export interface PredictionRequest {
  competition: string;
  home_team: string;
  away_team: string;
  match_date?: string;
  max_goals?: number;
}

// ---------------------------------------------------------------------------
// 第四阶段：特征工程相关类型
// ---------------------------------------------------------------------------
export interface FeatureSummary {
  home_last_5_form: string | null;
  away_last_5_form: string | null;
  home_last_10_form?: string | null;
  away_last_10_form?: string | null;
  home_points_per_match_last_5: number | null;
  away_points_per_match_last_5: number | null;
  home_goals_for_per_match_last_5: number | null;
  away_goals_for_per_match_last_5: number | null;
  home_goals_against_per_match_last_5: number | null;
  away_goals_against_per_match_last_5: number | null;
  home_win_rate_last_5: number | null;
  away_win_rate_last_5: number | null;
  home_volatility: number | null;
  away_volatility: number | null;
  home_decay_elo: number | null;
  away_decay_elo: number | null;
  decay_elo_gap: number | null;
  home_elo: number | null;
  away_elo: number | null;
  home_away_strength_gap: number | null;
  form_volatility_gap: number | null;
  half_life_days: number | null;
}

export interface ProbabilityAdjustment {
  before_adjustment: ModelOutcomeProb;
  after_adjustment: ModelOutcomeProb;
  max_probability_shift: number;
  adjustment_score: number | null;
  adjustment_reason: string;
  adjustment_applied: boolean;
}

export interface FeatureQuality {
  home_matches_available: number;
  away_matches_available: number;
  has_xg: boolean;
  has_shots: boolean;
  has_corners: boolean;
  has_cards: boolean;
  missing_feature_groups: string[];
}

export interface DoubleChance {
  home_or_draw: number;
  away_or_draw: number;
  home_or_away: number;
}

export interface BothTeamsToScore {
  yes: number;
  no: number;
}

export interface OverUnderThreshold {
  over: number;
  under: number;
}

export interface OverUnderGoals {
  ou0_5: OverUnderThreshold;
  ou1_5: OverUnderThreshold;
  ou2_5: OverUnderThreshold;
  ou3_5: OverUnderThreshold;
}

export interface DrawNoBet {
  home_win: number;
  away_win: number;
}

export interface CleanSheet {
  home: number;
  away: number;
}

export interface WinToNil {
  home: number;
  away: number;
}

export interface BettingMarkets {
  double_chance: DoubleChance;
  both_teams_to_score: BothTeamsToScore;
  over_under_goals: OverUnderGoals;
  draw_no_bet: DrawNoBet;
  clean_sheet: CleanSheet;
  win_to_nil: WinToNil;
}

export interface BookmakerOddsComparisonRow {
  bookmaker: string;
  provider: string;
  home_odds: number;
  draw_odds: number;
  away_odds: number;
  raw_implied_probabilities: Record<"home" | "draw" | "away", number>;
  implied_probabilities: Record<"home" | "draw" | "away", number>;
  edges: Record<"home" | "draw" | "away", number>;
  best_edge_outcome: "home" | "draw" | "away" | string;
  best_edge: number;
  overround: number;
  odds_timestamp?: string | null;
  match_date?: string | null;
  source_note: string;
}

export interface OddsComparison {
  available: boolean;
  rows: BookmakerOddsComparisonRow[];
  source_count: number;
  sources: string[];
  refresh_enabled: boolean;
  warnings: string[];
  disclaimer: string;
}

export interface PredictionResponse {
  competition: string;
  home_team: string;
  away_team: string;
  match_date: string | null;
  home_win_probability: number;
  draw_probability: number;
  away_win_probability: number;
  expected_goals_home: number;
  expected_goals_away: number;
  top_scores: ScoreProbability[];
  model_breakdown: Record<string, ModelOutcomeProb>;
  confidence: ConfidenceLevel;
  explanation: string;
  disclaimer: string;
  home_elo?: number | null;
  away_elo?: number | null;
  home_match_count?: number | null;
  away_match_count?: number | null;
  league_avg_home_goals?: number | null;
  league_avg_away_goals?: number | null;
  data_quality_note?: string | null;
  // 第四阶段字段（向后兼容，可选）
  feature_summary?: FeatureSummary | null;
  probability_adjustment?: ProbabilityAdjustment | null;
  feature_quality?: FeatureQuality | null;
  feature_explanation?: string | null;
  feature_payload?: Record<string, unknown> | null;
  // 第七阶段：增强数据
  enrichment_summary?: EnrichmentSummaryFE | null;
  enrichment_adjustment?: EnrichmentAdjustmentFE | null;
  enrichment_quality?: EnrichmentQualityFE | null;
  betting_markets?: BettingMarkets | null;
  odds_comparison?: OddsComparison | null;
}

// ---------------------------------------------------------------------------
// Phase 10：v2 预测 API(基于持久化 model_state,带 cache + 温度校准)
// ---------------------------------------------------------------------------
export interface PredictV2Request {
  home_team: string;
  away_team: string;
  competition: string;
  match_date?: string | null;
  home_odds?: number | null;
  draw_odds?: number | null;
  away_odds?: number | null;
  model?: string;
}

export interface PredictV2Response {
  model: string;
  competition: string;
  home_team: string;
  away_team: string;
  match_date: string;
  home_elo: number;
  away_elo: number;
  temperature: number;
  state_version: string;
  home_win_probability: number;
  draw_probability: number;
  away_win_probability: number;
  // 可选(传了 odds 才有)
  home_edge?: number | null;
  draw_edge?: number | null;
  away_edge?: number | null;
  home_ev?: number | null;
  draw_ev?: number | null;
  away_ev?: number | null;
  home_kelly_fraction?: number | null;
  draw_kelly_fraction?: number | null;
  away_kelly_fraction?: number | null;
  value_signal?: "strong_value" | "value" | "weak_signal" | "no_signal" | "avoid" | null;
  input_corrections?: string[];
  requested_input?: Record<string, string | null | undefined>;
  error?: string | null;
}

export interface BatchPredictV2Request {
  matches: PredictV2Request[];  // 1..50
}

export interface BatchPredictV2Summary {
  total: number;
  succeeded: number;
  failed: number;
  cache_hits: number;
  cache_fresh: number;
  total_ms: number;
  state_version: string;
}

export interface BatchPredictV2Response {
  results: PredictV2Response[];
  summary: BatchPredictV2Summary;
}

export interface CacheStats {
  enabled: boolean;
  rows: number;
  total_hits: number;
  ttl_days: number;
  max_rows: number;
  current_state_version: string;
  by_state_version: Record<string, number>;
}

export interface CacheClearResponse {
  cleared_rows: number;
  remaining_rows: number;
  older_than_days: number | null;
  cleared_at: string;
}

export interface MatchListParams {
  competition?: string;
  season?: string;
  team?: string;
  limit?: number;
  offset?: number;
  [k: string]: string | number | undefined;
}

// ---------------------------------------------------------------------------
// 第五阶段：回测 / 模型评估 / 概率校准
// ---------------------------------------------------------------------------
export type BacktestModelId =
  | "elo"
  | "poisson"
  | "dixon_coles"
  | "ensemble"
  | "adaptive_ensemble"
  | "feature_adjusted_ensemble";

export type CalibrationMethod =
  | "none"
  | "temperature_scaling"
  | "isotonic_regression"
  | "platt_scaling";

export interface BacktestRunRequest {
  competition: string;
  season_start: string;
  season_end: string;
  models: BacktestModelId[];
  min_training_matches: number;
  calibration_method: CalibrationMethod;
  calibration_train_fraction?: number;
  notes?: string | null;
}

export interface BacktestRunInfo {
  run_id: string;
  competition: string;
  season_start: string;
  season_end: string;
  models: BacktestModelId[];
  min_training_matches: number;
  calibration_method: CalibrationMethod;
  started_at: string | null;
  finished_at: string | null;
  status: string;
  total_candidate_matches: number;
  tested_matches: number;
  skipped_matches: number;
  best_model_by_log_loss: string | null;
  report_path: string | null;
  notes: string | null;
}

export interface BacktestRunResponse {
  run_id: string;
  status: string;
  total_candidate_matches: number;
  tested_matches: number;
  skipped_matches: number;
  best_model_by_log_loss: string | null;
  best_model_by_accuracy: string | null;
  best_model_by_brier: string | null;
  report_path: string | null;
  disclaimer: string;
  note: string | null;
}

export interface BacktestRunsListResponse {
  items: BacktestRunInfo[];
  total: number;
}

export interface BacktestMetric {
  run_id: string;
  model_name: BacktestModelId | string;
  total_matches: number;
  tested_matches: number;
  skipped_matches: number;
  accuracy: number | null;
  home_win_accuracy: number | null;
  draw_accuracy: number | null;
  away_win_accuracy: number | null;
  log_loss: number | null;
  brier_score: number | null;
  ranked_probability_score: number | null;
  expected_calibration_error: number | null;
  maximum_calibration_error: number | null;
  home_win_count: number;
  draw_count: number;
  away_win_count: number;
  home_win_hit_rate: number | null;
  draw_hit_rate: number | null;
  away_win_hit_rate: number | null;
  home_win_average_probability: number | null;
  draw_average_probability: number | null;
  away_win_average_probability: number | null;
  average_confidence: number | null;
  overconfidence_gap: number | null;
  created_at?: string | null;
}

export interface BacktestMetricsResponse {
  run_id: string;
  metrics: BacktestMetric[];
}

export interface BacktestPrediction {
  run_id: string;
  model_name: string;
  competition: string;
  season: string | null;
  match_date: string | null;
  home_team: string | null;
  away_team: string | null;
  actual_result: "H" | "D" | "A" | null;
  predicted_result: "H" | "D" | "A" | null;
  home_win_probability: number | null;
  draw_probability: number | null;
  away_win_probability: number | null;
  is_correct: boolean | null;
  log_loss: number | null;
  brier_score: number | null;
  training_matches_used: number;
  data_quality: string | null;
  skipped: boolean;
  skipped_reason: string | null;
  created_at?: string | null;
}

export interface BacktestPredictionsResponse {
  run_id: string;
  items: BacktestPrediction[];
  total: number;
  limit: number;
  offset: number;
}

export interface CalibrationBucket {
  bucket: string;
  lower: number;
  upper: number;
  match_count: number;
  average_confidence: number | null;
  actual_accuracy: number | null;
  calibration_gap: number | null;
}

export interface CalibrationResult {
  run_id: string;
  model_name: string;
  calibration_method: CalibrationMethod;
  enabled: boolean;
  note: string;
  before: {
    log_loss?: number | null;
    brier_score?: number | null;
    expected_calibration_error?: number | null;
  };
  after: {
    log_loss?: number | null;
    brier_score?: number | null;
    expected_calibration_error?: number | null;
  };
  buckets_before: CalibrationBucket[];
  buckets_after: CalibrationBucket[];
}

export interface BacktestCalibrationResponse {
  run_id: string;
  calibrations: CalibrationResult[];
}

export interface ModelComparison {
  run_id: string;
  model_name: string;
  tested_matches: number;
  accuracy: number | null;
  log_loss: number | null;
  brier_score: number | null;
  expected_calibration_error: number | null;
  home_win_hit_rate: number | null;
  draw_hit_rate: number | null;
  away_win_hit_rate: number | null;
  average_confidence: number | null;
  overconfidence_gap: number | null;
  best_model_by_log_loss: boolean;
  best_model_by_accuracy: boolean;
  best_model_by_brier: boolean;
  note: string;
}

export interface BacktestComparisonResponse {
  run_id: string;
  comparison: ModelComparison[];
  best_model_by_log_loss: string | null;
  best_model_by_accuracy: string | null;
  best_model_by_brier: string | null;
  note: string;
}

export interface BacktestReportResponse {
  run_id: string;
  report_markdown: string;
  disclaimer: string;
}

export interface BacktestHealthResponse {
  status: string;
  service: string;
  note: string;
  extra: Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// 第六阶段：赔率 / EV / Kelly / 价值信号
// ---------------------------------------------------------------------------
export type OddsProviderId =
  | "manual"
  | "market_average"
  | "bet365"
  | "pinnacle"
  | "william_hill"
  | "betway"
  | "interwetten"
  | "macauslot";

export interface MarketOdds {
  home: number | null;
  draw: number | null;
  away: number | null;
}

export interface ImpliedProbabilities {
  raw: { home: number | null; draw: number | null; away: number | null };
  normalized: { home: number | null; draw: number | null; away: number | null };
  overround: number | null;
  market_margin: string | null;
  overround_status: "ok" | "abnormal" | "high_margin" | "low_margin" | "partial";
}

export interface EVResult {
  edge: number | null;
  ev: number | null;
  ev_percent: string | null;
  is_positive_ev: boolean;
  model_probability: number | null;
  market_odds: number | null;
  implied_probability: number | null;
  note: string;
}

export interface KellyResult {
  raw_kelly: number;
  fractional_kelly: number;
  capped_fraction: number;
  exposure_percent: string;
  risk_level: "none" | "low" | "medium" | "high" | "avoid";
  note: string;
}

export type ValueSignalLevel =
  | "no_signal"
  | "weak_signal"
  | "moderate_signal"
  | "strong_signal"
  | "avoid";

export interface ValueSignal {
  best_value_outcome: "H" | "D" | "A" | null;
  signal_level: ValueSignalLevel;
  reason: string;
  warnings: string[];
}

export interface OddsAnalyzeRequest {
  competition: string;
  home_team: string;
  away_team: string;
  match_date?: string | null;
  market_odds?: MarketOdds | null;
  odds_provider?: OddsProviderId | string;
  kelly_multiplier?: number;
  max_exposure?: number;
}

export interface OddsAnalyzeResponse {
  competition: string;
  home_team: string;
  away_team: string;
  match_date: string | null;
  odds_provider: string;
  odds_available: boolean;
  odds_source: "manual" | "database" | "unavailable" | string;
  missing_odds_fields: string[];
  market_odds: MarketOdds;
  market_odds_normalized: Record<string, number | null>;
  model_probabilities: { home: number | null; draw: number | null; away: number | null };
  confidence: string | null;
  implied_probabilities: ImpliedProbabilities | null;
  ev: Record<"home" | "draw" | "away", EVResult>;
  kelly: Record<"home" | "draw" | "away", KellyResult>;
  value_signal: ValueSignal | null;
  explanation: string;
  disclaimer: string;
  warnings: string[];
  odds_quality: "ok" | "abnormal" | "high_margin" | string;
}

export interface ProvidersResponse {
  providers: OddsProviderId[];
  descriptions: Record<string, string>;
}

export interface MatchOddsResponse {
  found: boolean;
  competition: string | null;
  home_team: string | null;
  away_team: string | null;
  match_date: string | null;
  odds_provider: string;
  market_odds: MarketOdds;
  raw_odds: Record<string, { home: number | null; draw: number | null; away: number | null }>;
  missing_fields: string[];
  note: string;
}

export interface ValueReportResponse {
  report_markdown: string;
  disclaimer: string;
  run_id: string | null;
  generated_at: string | null;
}

export interface OddsHealthResponse {
  status: string;
  service: string;
  note: string;
  extra: Record<string, unknown>;
}

// ---------------------------------------------------------------------------
// 第七阶段：Provider + 增强数据
// ---------------------------------------------------------------------------
export interface ProviderInfo {
  provider: string;
  configured: boolean;
  enabled: boolean;
  is_paid: boolean;
  capabilities: string[];
  mode: string;
  rate_limit: { daily_limit: number; used_today: number };
  note: string;
}
export interface DataProvidersResponse {
  providers: ProviderInfo[];
  free_mode_only: boolean;
  disclaimer: string;
}
export interface ProviderHealthEntry {
  provider: string;
  configured: boolean;
  enabled: boolean;
  health: string;
  last_success: string | null;
  last_error: string | null;
  used_today: number;
  daily_limit: number;
  cache_hit_rate: number;
}
export interface ProviderHealthResponse {
  providers: ProviderHealthEntry[];
  free_mode_only: boolean;
  disclaimer: string;
}
export interface ProviderTestRequest {
  provider: string;
  competition?: string;
  season?: string;
}
export interface ProviderTestResponse {
  provider: string;
  configured: boolean;
  enabled: boolean;
  success: boolean;
  message: string;
  sample?: Record<string, unknown> | null;
  elapsed_ms?: number | null;
}

export interface InjuryItem {
  provider: string;
  provider_injury_id?: string | null;
  provider_match_id?: string | null;
  competition?: string | null;
  season?: string | null;
  match_date?: string | null;
  team: string;
  player_name: string;
  player_id?: string | null;
  injury_type?: string | null;
  injury_reason?: string | null;
  status: string;
  expected_return_date?: string | null;
  severity: string;
  is_key_player: boolean;
  source: string;
  data_quality: string;
  fetched_at?: string | null;
}
export interface LineupPlayer {
  provider: string;
  provider_match_id?: string | null;
  competition?: string | null;
  season?: string | null;
  match_date?: string | null;
  team: string;
  player_name: string;
  player_id?: string | null;
  position?: string | null;
  shirt_number?: number | null;
  is_starting: boolean;
  is_substitute: boolean;
  formation?: string | null;
  minutes_played?: number | null;
  source: string;
  data_quality: string;
  fetched_at?: string | null;
}
export interface LineupBlock {
  formation?: string | null;
  starting: LineupPlayer[];
  substitutes: LineupPlayer[];
  availability: "complete" | "partial" | "unavailable" | string;
  provider: string;
}
export interface LiveOddsEntry {
  provider: string;
  provider_match_id?: string | null;
  competition?: string | null;
  season?: string | null;
  match_date?: string | null;
  bookmaker: string;
  market_type: string;
  home_odds?: number | null;
  draw_odds?: number | null;
  away_odds?: number | null;
  overround?: number | null;
  odds_timestamp?: string | null;
  source: string;
  data_quality: string;
  fetched_at?: string | null;
}
export interface XGEntry {
  provider: string;
  provider_match_id?: string | null;
  competition?: string | null;
  season?: string | null;
  match_date?: string | null;
  home_team: string;
  away_team: string;
  home_xg?: number | null;
  away_xg?: number | null;
  home_np_xg?: number | null;
  away_np_xg?: number | null;
  source: string;
  data_quality: string;
  fetched_at?: string | null;
}
export interface EnrichmentDataQuality {
  has_injuries: boolean;
  has_lineups: boolean;
  has_live_odds: boolean;
  has_xg: boolean;
  providers_used: string[];
  missing_groups: string[];
  last_updated: string | null;
  freshness: string;
  note: string;
}
export interface MatchEnrichment {
  competition: string;
  home_team: string;
  away_team: string;
  match_date: string | null;
  fixture: Record<string, unknown>;
  injuries: { home_team: InjuryItem[]; away_team: InjuryItem[] };
  lineups: { home_team: LineupBlock; away_team: LineupBlock };
  live_odds: {
    items: LiveOddsEntry[];
    market_average: { home_odds: number | null; draw_odds: number | null; away_odds: number | null } | null;
    freshness: string;
    last_updated: string | null;
    note: string;
  };
  xg: Record<string, unknown>;
  data_quality: EnrichmentDataQuality;
  disclaimer: string;
}
export interface EnrichmentSyncRequest {
  provider: string;
  competition?: string | null;
  season?: string | null;
  date?: string | null;
  sync_types: string[];
}
export interface EnrichmentSyncResponse {
  provider: string;
  synced: Record<string, number>;
  failed: string[];
  cached: boolean;
  note: string;
  disclaimer: string;
}
export interface InjuriesResponse {
  items: InjuryItem[];
  total: number;
  provider: string;
  cached: boolean;
}
export interface LineupsResponse {
  home_team: LineupBlock;
  away_team: LineupBlock;
  provider: string;
  cached: boolean;
  note: string;
}
export interface LiveOddsEnrichmentResponse {
  items: LiveOddsEntry[];
  total: number;
  freshness: string;
  provider: string;
  cached: boolean;
}
export interface XGResponse {
  home_xg: number | null;
  away_xg: number | null;
  home_np_xg: number | null;
  away_np_xg: number | null;
  coverage: number;
  sample_size: number;
  provider: string;
  cached: boolean;
}
export interface EnrichmentReportResponse {
  report_markdown: string;
  disclaimer: string;
  generated_at: string | null;
}

// PredictResponse 增强数据字段
export interface EnrichmentSummaryFE {
  has_injuries: boolean;
  has_lineups: boolean;
  has_live_odds: boolean;
  has_xg: boolean;
  home_injury_count: number | null;
  away_injury_count: number | null;
  home_key_player_out_count: number | null;
  away_key_player_out_count: number | null;
  home_formation: string | null;
  away_formation: string | null;
  home_recent_xg_for: number | null;
  away_recent_xg_for: number | null;
  live_market_home_probability: number | null;
  live_market_draw_probability: number | null;
  live_market_away_probability: number | null;
  note: string;
}
export interface EnrichmentAdjustmentFE {
  before_enrichment: { home_win: number; draw: number; away_win: number };
  after_enrichment: { home_win: number; draw: number; away_win: number };
  max_enhancement_probability_shift: number;
  adjustment_score: number | null;
  adjustment_reason: string;
}
export interface EnrichmentQualityFE {
  providers_used: string[];
  missing_groups: string[];
  data_freshness: string;
  last_updated: string | null;
  note: string;
}

// ---------------------------------------------------------------------------
// 第八阶段：用户系统 / 鉴权 / 订阅 / 报告 / 管理后台
// ---------------------------------------------------------------------------
export type UserRole = "guest" | "free" | "pro" | "admin";

export interface UserPublic {
  user_id: string;
  email: string;
  name: string;
  avatar_url?: string | null;
  role: UserRole;
  plan_code: string;
}

export interface UsageBucket {
  used_today: number;
  limit: number;
  remaining: number;
}

export interface UserMeResponse {
  user_id: string;
  email: string;
  name: string;
  avatar_url: string | null;
  role: UserRole;
  plan_code: string;
  subscription_status: "none" | "trialing" | "active" | "past_due" | "cancelled" | "expired";
  current_period_end: string | null;
  usage: {
    prediction: UsageBucket;
    odds_analysis: UsageBucket;
    backtest: UsageBucket;
  };
  needs_disclaimer_ack: boolean;
  disclaimer_acknowledged_version: string | null;
  current_disclaimer_version: string;
}

export interface GoogleLoginResponse {
  login_url: string;
  configured: boolean;
}

export interface GoogleCallbackRequest {
  code: string;
  state?: string;
}

export interface GoogleCallbackResponse {
  access_token: string;
  token_type: string;
  user: UserPublic;
}

export interface DisclaimerStatus {
  requires_ack: boolean;
  current_version: string;
  acknowledged_version: string | null;
  acknowledged_at: string | null;
}

export interface PlanPublic {
  plan_code: string;
  name: string;
  price_monthly: number;
  price_yearly: number;
  currency: string;
  features: string[];
  daily_prediction_limit: number;
  daily_odds_analysis_limit: number;
  daily_backtest_limit: number;
  can_export_pdf: boolean;
  can_access_backtest: boolean;
  can_access_admin: boolean;
  is_current: boolean;
}

export interface PlansResponse {
  plans: PlanPublic[];
  configured: boolean;
  disclaimer: string;
}

export interface CheckoutResponse {
  checkout_url: string | null;
  configured: boolean;
  provider: string;
  error?: string | null;
  note?: string | null;
}

export interface SubscriptionPublic {
  subscription_id: string;
  plan_code: string;
  status: string;
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  provider: string;
}

export interface BillingHistoryItem {
  event_id: string;
  provider: string;
  event_type: string;
  user_id: string | null;
  subscription_id: string | null;
  processed: boolean;
  error: string | null;
  created_at: string | null;
}
export interface BillingHistoryResponse {
  items: BillingHistoryItem[];
  total: number;
}

export interface PredictionHistoryItem {
  history_id: string;
  competition: string | null;
  home_team: string | null;
  away_team: string | null;
  match_date: string | null;
  home_win_probability: number | null;
  draw_probability: number | null;
  away_win_probability: number | null;
  confidence: string | null;
  explanation: string | null;
  created_at: string | null;
}
export interface PredictionHistoryListResponse {
  items: PredictionHistoryItem[];
  total: number;
}
export interface PredictionHistoryDetail extends PredictionHistoryItem {
  user_id: string;
  feature_summary: Record<string, unknown> | null;
  enrichment_summary: Record<string, unknown> | null;
}

export interface OddsAnalysisHistoryItem {
  analysis_id: string;
  competition: string | null;
  home_team: string | null;
  away_team: string | null;
  match_date: string | null;
  odds_provider: string | null;
  home_odds: number | null;
  draw_odds: number | null;
  away_odds: number | null;
  explanation: string | null;
  created_at: string | null;
}
export interface OddsAnalysisHistoryList {
  items: OddsAnalysisHistoryItem[];
  total: number;
}

export interface BacktestHistoryItem {
  backtest_id: string;
  run_id: string | null;
  competition: string | null;
  season_start: string | null;
  season_end: string | null;
  models: string[];
  metrics: Record<string, unknown>;
  report_path: string | null;
  created_at: string | null;
}
export interface BacktestHistoryList {
  items: BacktestHistoryItem[];
  total: number;
}

export interface ExportedReport {
  report_id: string;
  user_id: string;
  report_type: string;
  source_id: string | null;
  title: string | null;
  format: string;
  file_path: string;
  public_share_token: string | null;
  is_public: boolean;
  created_at: string | null;
  expires_at: string | null;
}
export interface ExportedReportList {
  items: ExportedReport[];
  total: number;
}

export interface ReportExportRequest {
  report_type: "prediction" | "odds_analysis" | "backtest" | "coverage" | "enrichment";
  source_id: string;
  format: "pdf" | "markdown";
  title?: string | null;
  is_public?: boolean;
}
export interface ReportExportResponse {
  report_id: string;
  format: string;
  download_url: string;
  file_size: number;
  created_at: string;
  title: string | null;
  is_public: boolean;
  public_share_url: string | null;
  note?: string | null;
}
export interface ReportShareResponse {
  report_id: string;
  is_public: boolean;
  public_share_token: string | null;
  public_share_url: string | null;
}
export interface ReportPublicView {
  report_id: string;
  report_type: string;
  title: string | null;
  format: string;
  created_at: string | null;
  body_markdown: string;
  body_html: string | null;
  download_url: string | null;
  disclaimer: string;
}

// Admin
export interface AdminOverview {
  users: { total: number; free: number; pro: number; admin: number };
  usage_today: {
    predictions: number;
    odds_analyses: number;
    backtests: number;
    report_exports: number;
  };
  billing: { active_subscriptions: number; monthly_recurring_revenue: number };
  providers: { api_calls_today: number; estimated_cost_today: number };
  generated_at: string;
}
export interface AdminUser {
  user_id: string;
  email: string;
  name: string | null;
  role: UserRole;
  plan_code: string;
  status: string;
  subscription_status: string;
  current_period_end: string | null;
  created_at: string | null;
  last_login_at: string | null;
}
export interface AdminUserList {
  items: AdminUser[];
  total: number;
}
export interface AdminSubscription {
  subscription_id: string;
  user_id: string;
  plan_code: string;
  provider: string;
  status: string;
  current_period_start: string | null;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  created_at: string | null;
}
export interface AdminSubscriptionList {
  items: AdminSubscription[];
  total: number;
}
export interface AdminUsagePoint {
  date: string;
  count: number;
}
export interface AdminUsage {
  today: {
    predictions: number;
    odds_analyses: number;
    backtests: number;
    report_exports: number;
  };
  series: Record<string, AdminUsagePoint[]>;
}
export interface AdminBillingEvent {
  event_id: string;
  provider: string;
  event_type: string;
  user_id: string | null;
  subscription_id: string | null;
  processed: boolean;
  error: string | null;
  created_at: string | null;
}
export interface AdminBillingEventList {
  items: AdminBillingEvent[];
  total: number;
}
export interface AdminProviderCost {
  provider: string;
  calls_today: number;
  daily_limit: number;
  estimated_cost_usd: number;
  enabled: boolean;
  is_paid: boolean;
  cache_hit_rate: number;
  note: string | null;
}
export interface AdminProviderCostList {
  items: AdminProviderCost[];
  disclaimer: string;
}
export interface AdminSystemHealth {
  database_connected: boolean;
  plan_seed_present: boolean;
  providers_configured: string[];
  google_oauth_configured: boolean;
  creem_configured: boolean;
  resend_configured: boolean;
  version: string;
  note: string | null;
}
export interface AdminAuditLog {
  admin_user_id: string;
  action: string;
  target_type: string | null;
  target_id: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string | null;
}
export interface AdminAuditLogList {
  items: AdminAuditLog[];
  total: number;
}

// ---------------------------------------------------------------------------
// 第九阶段：SEO 类型
// ---------------------------------------------------------------------------
export interface SeoLeague {
  slug: string;
  name: string;
  country: string | null;
  match_count: number;
  team_count: number;
  season_count: number;
  goal_count: number;
  home_win_pct: number | null;
  draw_pct: number | null;
  away_win_pct: number | null;
  seasons: string[];
  updated_at: string | null;
}
export interface SeoLeagueList {
  items: SeoLeague[];
  total: number;
}
export interface SeoTeam {
  slug: string;
  name: string;
  competition: string | null;
  competition_slug: string | null;
  match_count: number;
  updated_at: string | null;
}
export interface SeoTeamList {
  items: SeoTeam[];
  total: number;
}
export interface SeoTeamDetail {
  team: SeoTeam;
  stats: {
    matches: number;
    wins: number;
    draws: number;
    losses: number;
    goals_for: number;
    goals_against: number;
    home_matches: number;
    home_wins: number;
    home_goals_for: number;
    home_goals_against: number;
    away_matches: number;
    away_wins: number;
    away_goals_for: number;
    away_goals_against: number;
    elo: number | null;
    form_last5: string | null;
    form_last10: string | null;
  } | null;
  recent_matches: Array<{
    id: number | null;
    date: string;
    competition: string | null;
    home: string;
    away: string;
    home_goals: number | null;
    away_goals: number | null;
  }>;
  common_opponents: Array<{ name: string; slug: string; matches: number }>;
}
export interface SeoCompareResult {
  home: { slug: string; name: string; matches: number };
  away: { slug: string; name: string; matches: number };
  head_to_head: Array<{
    date: string;
    competition: string | null;
    home: string;
    away: string;
    home_goals: number | null;
    away_goals: number | null;
  }>;
  summary: { home_wins: number; draws: number; away_wins: number; total: number };
  available: boolean;
}
export interface SeoMatchPreview {
  match: {
    id: number | null;
    date: string;
    competition: string | null;
    home: string;
    home_slug: string;
    away: string;
    away_slug: string;
    home_goals: number | null;
    away_goals: number | null;
    status: string | null;
  };
  head_to_head: Array<{
    date: string;
    home: string;
    away: string;
    home_goals: number | null;
    away_goals: number | null;
  }>;
  home_recent: Array<{
    date: string;
    home: string;
    away: string;
    home_goals: number | null;
    away_goals: number | null;
  }>;
  away_recent: Array<{
    date: string;
    home: string;
    away: string;
    home_goals: number | null;
    away_goals: number | null;
  }>;
  data_quality: string;
}
export interface SeoMatchList {
  items: Array<{
    id: number | null;
    date: string;
    competition: string | null;
    home: string;
    home_slug: string;
    away: string;
    away_slug: string;
    home_goals: number | null;
    away_goals: number | null;
    status: string | null;
  }>;
  total: number;
}
export interface SeoWorldcup {
  year: number;
  match_count: number;
  goal_count: number;
  has_knockout: boolean;
  champion: string | null;
  has_results: boolean;
  host: string | null;
  note: string | null;
}
export interface SeoWorldcupList {
  items: SeoWorldcup[];
  total: number;
}
export interface SeoGlossaryEntry {
  slug: string;
  title: string;
  category: string;
  summary: string;
}
export interface SeoGlossaryList {
  items: SeoGlossaryEntry[];
  total: number;
}
export interface SeoGuideEntry {
  slug: string;
  title: string;
  description: string;
  category: string;
  updated: string;
}
export interface SeoGuideList {
  items: SeoGuideEntry[];
  total: number;
}
