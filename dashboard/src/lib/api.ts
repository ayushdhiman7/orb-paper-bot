const apiBase = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

export type DashboardRange = "1D" | "7D" | "30D" | "ALL";

export type PaperTrade = {
  id: number | string; ts: string; symbol: string; side: string; qty: number;
  entry: number; exit: number | null; pnl: number | null; reason: string | null;
  status?: string; last_price?: number | null; last_price_ts?: string | null;
  llm_decision?: string | null; llm_reason?: string | null; exit_estimated?: boolean;
};
export type ControlTrade = {
  id: number | string; trade_id: number | string | null; signal_id?: string | null;
  symbol: string; variant: string; side?: string | null; qty?: number | null;
  entry_price?: number | null; entry_fee?: number | null; exit_price: number | null;
  exit_reason: string | null; ai_decision?: string | null; ai_reason?: string | null;
  pnl: number | null; baseline_pnl: number | null; ts: string; entry_ts?: string | null;
};
export type BacktestRun = {
  id: number | string; created_at: string; summary_md: string | null;
  result: Record<string, any>;
};
export type DashboardData = { trades: PaperTrade[]; openPositions: PaperTrade[]; controls: ControlTrade[]; backtests: BacktestRun[] };

export async function loadDashboardData(range: DashboardRange): Promise<DashboardData> {
  if (!apiBase) throw new Error("Backend API is not configured. Set VITE_API_BASE_URL.");
  const response = await fetch(`${apiBase}/api/dashboard?range=${range}`, {
    headers: { Accept: "application/json" },
    credentials: "include",
  });
  if (!response.ok) throw new Error(`Dashboard API returned HTTP ${response.status}.`);
  const payload: unknown = await response.json();
  if (!payload || typeof payload !== "object") throw new Error("Dashboard API returned an invalid response.");
  const data = payload as Record<string, unknown>;
  if (!Array.isArray(data.trades) || !Array.isArray(data.controls) || !Array.isArray(data.backtests)) {
    throw new Error("Dashboard API must return trades, controls, and backtests arrays.");
  }
  return {
    trades: data.trades as PaperTrade[],
    openPositions: (Array.isArray(data.open_positions) ? data.open_positions : (data.trades as PaperTrade[]).filter(t => t.status === "open")) as PaperTrade[],
    controls: data.controls as ControlTrade[],
    backtests: data.backtests as BacktestRun[],
  };
}


export async function requestManualExit(tradeId: number | string, controlToken: string): Promise<{ request_id: number; status: string; symbol: string }> {
  if (!apiBase) throw new Error("Backend API is not configured.");
  const response = await fetch(`${apiBase}/api/paper-trades/${encodeURIComponent(String(tradeId))}/manual-exit`, {
    method: "POST",
    headers: { Accept: "application/json", Authorization: `Bearer ${controlToken}` },
    credentials: "include",
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : `Manual exit request failed (HTTP ${response.status}).`);
  return payload as { request_id: number; status: string; symbol: string };
}


export type BotSettings = {
  scan_interval_seconds: number;
  position_review_seconds: number;
  risk_per_trade_pct: number;
  daily_loss_cap_pct: number;
  max_open_positions: number;
  max_trades_per_day: number;
  breakeven_r: number;
  profit_protection_r: number;
  protected_profit_r: number;
  trailing_start_r: number;
  square_off_time: string;
  stale_quote_seconds: number;
  ai_position_min_confidence: number;
  emergency_stop: boolean;
  sentiment_enabled: boolean;
  ai_position_management_enabled: boolean;
  paper_only: true;
};
export type BotSettingsResponse = { settings: BotSettings; version: number; updated_at: string };

export async function loadBotSettings(): Promise<BotSettingsResponse> {
  if (!apiBase) throw new Error("Backend API is not configured.");
  const response = await fetch(`${apiBase}/api/settings`, { headers: { Accept: "application/json" }, credentials: "include" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : `Settings API returned HTTP ${response.status}.`);
  return payload as BotSettingsResponse;
}

export async function saveBotSettings(settings: Partial<Omit<BotSettings, "paper_only">>, controlToken: string): Promise<BotSettingsResponse> {
  if (!apiBase) throw new Error("Backend API is not configured.");
  const response = await fetch(`${apiBase}/api/settings`, {
    method: "PUT",
    headers: { Accept: "application/json", "Content-Type": "application/json", Authorization: `Bearer ${controlToken}` },
    credentials: "include",
    body: JSON.stringify(settings),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : `Settings save failed (HTTP ${response.status}).`);
  return payload as BotSettingsResponse;
}


export async function loadResearch(): Promise<any> {
  const response = await fetch(`${apiBase}/api/research/under-25`, { headers: { Accept: "application/json" } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Unable to load the research report.");
  return payload;
}

export const JOB_STATUSES = ["new", "saved", "applied", "interview", "rejected", "ignored"] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];
export type JobPrep = { why_fit?: string; red_flags?: string[]; prep_focus?: string[]; company_links?: Record<string, string>; source?: string };
export type Job = {
  id: number; source: string; title: string; company: string; location: string; url: string;
  posted_at: string | null; salary: string; score: number; reasons: string[];
  interview_questions: string[]; prep: JobPrep; status: JobStatus; notes: string; digest_date: string;
};

export async function loadJobs(days: number): Promise<Job[]> {
  if (!apiBase) throw new Error("Backend API is not configured. Set VITE_API_BASE_URL.");
  const response = await fetch(`${apiBase}/api/jobs?days=${days}`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Jobs API returned HTTP ${response.status}.`);
  const payload = (await response.json()) as { jobs?: Job[] };
  if (!Array.isArray(payload.jobs)) throw new Error("Jobs API returned an invalid response.");
  return payload.jobs;
}

export async function updateJob(id: number, changes: { status?: JobStatus; notes?: string }): Promise<void> {
  const response = await fetch(`${apiBase}/api/jobs/${id}`, {
    method: "PATCH",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });
  if (!response.ok) throw new Error(`Update failed (HTTP ${response.status}).`);
}
