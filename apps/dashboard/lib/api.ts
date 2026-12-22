const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

async function request(path: string, opts: RequestInit = {}): Promise<unknown> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...opts.headers },
    ...opts,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${res.status} ${res.statusText} ${text}`);
  }
  return res.json();
}

export interface ExecutionSummary {
  execution_id: string;
  agent_id: string;
  project_name: string | null;
  started_at: string;
  ended_at: string | null;
  status: string;
  event_count: number;
}

export interface ErrorInfo {
  type: string | null;
  message: string | null;
  traceback: string | null;
  code: string | null;
}

export interface Event {
  event_id: string;
  execution_id: string;
  agent_id: string;
  event_type: string;
  timestamp: string;
  model_id: string | null;
  tool_name: string | null;
  duration_ms: number | null;
  input: unknown;
  output: unknown;
  error: ErrorInfo | null;
  trace_id: string;
  span_id: string;
  parent_span_id: string | null;
}

export interface ExecutionDetail {
  execution_id: string;
  agent_id: string;
  project_name: string | null;
  started_at: string;
  ended_at: string | null;
  status: string;
  total_duration_ms: number | null;
  event_count: number;
  error: ErrorInfo | null;
  events: Event[];
}

export interface ListExecutionsResponse {
  count: number;
  executions: ExecutionSummary[];
}

export interface ReplayResponse {
  execution_id: string;
  mode: string;
  status: string;
  external_operations_executed: boolean;
  tool_call_count: number;
  error_count: number;
  total_duration_ms: number | null;
  steps: ReplayStep[];
  summary: Record<string, unknown>;
}

export interface ReplayStep {
  step: number;
  event_type: string;
  tool_name: string | null;
  model_id: string | null;
  input: unknown;
  output: unknown;
  error: unknown;
  duration_ms: number | null;
  timestamp: string | null;
}

export interface CompareResponse {
  baseline_execution_id: string;
  candidate_execution_id: string;
  baseline_status: string;
  candidate_status: string;
  baseline_duration_ms: number | null;
  candidate_duration_ms: number | null;
  duration_delta_ms: number | null;
  baseline_tool_calls: number;
  candidate_tool_calls: number;
  tool_call_delta: number;
  tool_sequence_changed: boolean;
  baseline_tool_sequence: string[];
  candidate_tool_sequence: string[];
  baseline_error_count: number;
  candidate_error_count: number;
  error_delta: number;
  baseline_tokens: number | null;
  candidate_tokens: number | null;
  token_delta: number | null;
  regression_detected: boolean;
}

export interface IngestEventResponse {
  status: string;
  event_id: string;
}

export interface HealthResponse {
  status: string;
}

export async function listExecutions(params?: {
  agent_id?: string;
  project_name?: string;
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<ListExecutionsResponse> {
  const qs = new URLSearchParams();
  if (params?.agent_id) qs.set("agent_id", params.agent_id);
  if (params?.project_name) qs.set("project_name", params.project_name);
  if (params?.status) qs.set("status", params.status);
  if (params?.limit !== undefined) qs.set("limit", String(params.limit));
  if (params?.offset !== undefined) qs.set("offset", String(params.offset));
  return (await request(`/api/v1/executions?${qs.toString()}`)) as ListExecutionsResponse;
}

export async function getExecution(
  executionId: string,
): Promise<ExecutionDetail> {
  return (await request(
    `/api/v1/executions/${encodeURIComponent(executionId)}`,
  )) as ExecutionDetail;
}

export async function deleteExecution(executionId: string): Promise<void> {
  await request(`/api/v1/executions/${encodeURIComponent(executionId)}`, {
    method: "DELETE",
  });
}

export async function replayExecution(
  executionId: string,
): Promise<ReplayResponse> {
  return (await request(`/api/v1/replay/${encodeURIComponent(executionId)}`, {
    method: "POST",
  })) as ReplayResponse;
}

export async function compareExecutions(
  baseline: string,
  candidate: string,
): Promise<CompareResponse> {
  const qs = new URLSearchParams({ baseline, candidate });
  return (await request(`/api/v1/compare?${qs.toString()}`, {
    method: "POST",
  })) as CompareResponse;
}

export interface IngestEventInput {
  event_id: string;
  execution_id: string;
  agent_id: string;
  event_type: string;
  trace_id: string;
  span_id: string;
  parent_span_id?: string | null;
  model_id?: string | null;
  tool_name?: string | null;
  duration_ms?: number | null;
  input?: unknown;
  output?: unknown;
  error?: unknown;
  metadata?: unknown;
}

export async function ingestEvent(
  event: IngestEventInput,
): Promise<IngestEventResponse> {
  return (await request("/api/v1/events", {
    method: "POST",
    body: JSON.stringify(event),
  })) as IngestEventResponse;
}

export async function healthCheck(): Promise<HealthResponse> {
  return (await request("/health")) as HealthResponse;
}
