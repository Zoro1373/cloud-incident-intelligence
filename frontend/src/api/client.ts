/**
 * Typed REST & WebSocket API Client for Cloud Infrastructure Incident Intelligence & Autonomous Recovery System.
 */

export type UserRole = "viewer" | "engineer" | "security_approver" | "admin";

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  username: string;
  role: UserRole;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export interface DependenciesHealthResponse {
  database?: boolean | string;
  hindsight_configured?: boolean;
  hindsight_sdk_installed?: boolean;
  llm_configured?: boolean;
  supervisor_configured?: boolean;
  [key: string]: unknown;
}

export interface IncidentCreatePayload {
  title: string;
  description: string;
  cloud_provider: string;
  service: string;
  environment: string;
  severity_hint: "SEV1" | "SEV2" | "SEV3" | "SEV4";
  categories: string[];
}

export interface Incident {
  id: string;
  created_at: string;
  updated_at: string;
  source: string;
  title: string;
  description: string;
  cloud_provider: string;
  service: string;
  environment: string;
  categories: string[];
  severity: string;
  state: string;
  knowledge_class: "KNOWN" | "RELATED" | "UNKNOWN" | null;
  knowledge_signals: Record<string, unknown> | null;
  symptoms: string[];
  root_cause_status: string;
  root_cause_summary: string | null;
  resolution_summary: string | null;
  verification_status: string;
  human_confirmation: {
    user: string;
    timestamp: string;
    notes: string;
  } | null;
}

export interface EvidenceItem {
  tool_call_id: string;
  excerpt_sha256: string;
  excerpt: string;
}

export interface Finding {
  id: string;
  agent_id: string;
  kind: "CONFIRMED_FACT" | "SUSPECTED_CAUSE" | "AI_HYPOTHESIS";
  statement: string;
  evidence: EvidenceItem[];
  confidence: number;
  time_range?: Record<string, unknown> | null;
  disproved_by?: string | null;
}

export interface Hypothesis {
  statement: string;
  confidence: number;
  would_be_disproved_by: string;
}

export interface AgentReport {
  schema_version: string;
  incident_id: string;
  agent_id: string;
  status: "COMPLETE" | "PARTIAL" | "FAILED";
  findings: Finding[];
  hypotheses: Hypothesis[];
  could_not_verify: string[];
  memory_candidates: Record<string, unknown>[];
  created_at: string;
}

export interface ConsolidatedAssessment {
  incident_id: string;
  ranked_causes: Array<{
    statement: string;
    confidence: number;
    kind: string;
    agent_id: string;
    evidence_count: number;
  }>;
  conflicts: Array<Record<string, unknown>>;
  remediation_plan: Array<{
    action_id: string;
    tool: string;
    parameters: Record<string, unknown>;
    target_resources: string[];
    rationale: string;
    risk_level: number;
    parameters_hash: string;
  }>;
}

export interface RecalledMemoryItem {
  memory_id: string;
  content: string;
  bank_id: string;
  provenance: "VERIFIED" | "UNVERIFIED";
  score: number;
  incident_id: string | null;
  service: string | null;
  categories: string[];
  agent_id: string | null;
}

export interface RecallResponse {
  query: string;
  requesting_agent: string;
  items: RecalledMemoryItem[];
  verified_count: number;
  unverified_count: number;
}

export interface CausalNode {
  node_id: string;
  agent_id: string;
  service: string;
  role: "ROOT_CAUSE" | "PROPAGATION_HOP" | "SURFACE_SYMPTOM";
  statement: string;
  confidence: number;
  evidence_refs: string[];
}

export interface RootCauseCorrelationResult {
  incident_id: string;
  knowledge_class: string;
  primary_root_cause: string;
  root_cause_agent: string;
  overall_confidence: number;
  causal_chain: CausalNode[];
  inter_agent_conflicts: string[];
  hindsight_refl_synthesis: string | null;
  known_anti_patterns: string[];
}

export interface RunbookStep {
  step_number: number;
  phase: "PRE_FLIGHT" | "DIAGNOSIS" | "REMEDIATION" | "VERIFICATION" | "ROLLBACK";
  title: string;
  command_or_tool: string;
  risk_level: number;
  requires_approval: boolean;
  expected_outcome: string;
}

export interface GeneratedRunbookResponse {
  incident_id: string;
  title: string;
  service: string;
  knowledge_class: string;
  provenance_warning: string | null;
  do_not_execute_warnings: string[];
  steps: RunbookStep[];
  markdown_content: string;
}

export interface ChangeImpactReport {
  incident_id: string;
  service: string;
  detected_changes: string[];
  directly_affected_services: string[];
  downstream_blast_radius: string[];
  blast_radius_score: number;
  sla_breach_risk: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  recommended_safeguards: string[];
}

export interface TimelineEvent {
  seq: number;
  timestamp: string;
  actor: string;
  event_type: string;
  summary: string;
}

export interface PostMortemResponse {
  incident_id: string;
  title: string;
  service: string;
  severity: string;
  state: string;
  knowledge_class: string;
  root_cause_summary: string;
  resolution_summary: string;
  verification_status: string;
  timeline: TimelineEvent[];
  contributing_factors: string[];
  failed_or_rolled_back_actions: string[];
  action_items: string[];
  hindsight_lessons: string;
  markdown_content: string;
}

export interface RecoveryPoint {
  id: string;
  action_id: string;
  resource_id: string;
  recovery_type: string;
  captured_at: string | null;
  storage_location: string;
  checksum: string;
  verified_restorable: boolean;
  restore_tested_at: string | null;
}

export interface ActionDetail {
  id: string;
  incident_id: string;
  proposed_by: string;
  tool: string;
  parameters: Record<string, unknown>;
  target_resources: string[];
  rationale: string;
  evidence_refs: string[];
  risk_level: number;
  idempotency_key: string;
  recovery_mechanism: string;
  status: string;
  parameters_hash: string;
  recovery_points: RecoveryPoint[];
}

export interface ApprovalItem {
  id: string;
  action_id: string;
  requested_at: string;
  approver_user: string | null;
  decision: string | null;
  decided_at: string | null;
  comment: string | null;
  parameters_hash: string;
  expires_at: string | null;
  additional_confirmation: Record<string, unknown> | null;
}

export interface ApprovalDecisionPayload {
  decision: "APPROVED" | "REJECTED";
  comment: string;
  parameters_hash: string;
  confirm_resource_name?: string;
}

export interface SpecialistActivityItem {
  agent_id: string;
  reports_count: number;
  avg_confidence: number;
}

export interface AnalyticsSummary {
  total_incidents: number;
  open_incidents: number;
  resolved_or_closed_incidents: number;
  halted_or_escalated_incidents: number;
  estimated_mttr_seconds: number;
  by_severity: Record<string, number>;
  by_state: Record<string, number>;
  by_knowledge_class: Record<string, number>;
  total_actions_proposed: number;
  actions_succeeded: number;
  actions_rolled_back: number;
  actions_awaiting_approval: number;
  total_recovery_points_captured: number;
  verified_memories_retained: number;
  specialist_activity: SpecialistActivityItem[];
  audit_chain_valid: boolean;
  audit_records_count: number;
}

export interface AuditRecord {
  seq: number;
  ts: string;
  actor: string;
  event_type: string;
  incident_id: string | null;
  action_id: string | null;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface AuditVerificationResult {
  valid: boolean;
  total_records: number;
  broken_at_seq: number | null;
  error_reason: string | null;
}

export interface IncidentWebSocketEvent {
  event: string;
  incident_id: string;
  status?: string;
  timestamp?: string;
  payload?: Record<string, unknown>;
}

const API_BASE = "/api/v1";

class ApiClient {
  private token: string | null = null;

  public setToken(token: string | null): void {
    this.token = token;
  }

  public getToken(): string | null {
    return this.token;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(init.headers as Record<string, string> | undefined),
    };

    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }

    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
    });

    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = await res.json();
        detail = body.detail || body.error?.message || JSON.stringify(body);
      } catch {
        // Ignore parse error
      }
      throw new Error(detail);
    }

    return (await res.json()) as T;
  }

  // --- Auth & Health ---
  public async issueRoleToken(username: string, role: UserRole): Promise<AuthTokenResponse> {
    const resp = await this.request<AuthTokenResponse>("/auth/token", {
      method: "POST",
      body: JSON.stringify({ username, role }),
    });
    this.setToken(resp.access_token);
    return resp;
  }

  public async getHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health");
  }

  public async getDependenciesHealth(): Promise<DependenciesHealthResponse> {
    return this.request<DependenciesHealthResponse>("/health/dependencies");
  }

  // --- Incidents ---
  public async listIncidents(params?: {
    state?: string;
    severity?: string;
    service?: string;
  }): Promise<Incident[]> {
    const query = new URLSearchParams();
    if (params?.state) query.set("state", params.state);
    if (params?.severity) query.set("severity", params.severity);
    if (params?.service) query.set("service", params.service);
    const qs = query.toString();
    return this.request<Incident[]>(`/incidents${qs ? `?${qs}` : ""}`);
  }

  public async createIncident(payload: IncidentCreatePayload): Promise<Incident> {
    return this.request<Incident>("/incidents", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  public async getIncident(incidentId: string): Promise<Incident> {
    return this.request<Incident>(`/incidents/${encodeURIComponent(incidentId)}`);
  }

  public async getIncidentReports(incidentId: string): Promise<AgentReport[]> {
    return this.request<AgentReport[]>(`/incidents/${encodeURIComponent(incidentId)}/reports`);
  }

  public async getIncidentAssessment(incidentId: string): Promise<ConsolidatedAssessment> {
    return this.request<ConsolidatedAssessment>(`/incidents/${encodeURIComponent(incidentId)}/assessment`);
  }

  public async getIncidentMemory(incidentId: string): Promise<RecallResponse> {
    return this.request<RecallResponse>(`/incidents/${encodeURIComponent(incidentId)}/memory`);
  }

  public async getIncidentCorrelation(incidentId: string): Promise<RootCauseCorrelationResult> {
    return this.request<RootCauseCorrelationResult>(`/incidents/${encodeURIComponent(incidentId)}/correlation`);
  }

  public async getIncidentRunbook(incidentId: string): Promise<GeneratedRunbookResponse> {
    return this.request<GeneratedRunbookResponse>(`/incidents/${encodeURIComponent(incidentId)}/runbook`);
  }

  public async getIncidentChangeImpact(incidentId: string): Promise<ChangeImpactReport> {
    return this.request<ChangeImpactReport>(`/incidents/${encodeURIComponent(incidentId)}/change-impact`);
  }

  public async getIncidentPostmortem(incidentId: string): Promise<PostMortemResponse> {
    return this.request<PostMortemResponse>(`/incidents/${encodeURIComponent(incidentId)}/postmortem`);
  }

  public async confirmIncidentResolution(
    incidentId: string,
    notes: string,
    rootCauseStatus = "CONFIRMED"
  ): Promise<Incident> {
    return this.request<Incident>(`/incidents/${encodeURIComponent(incidentId)}/confirm-resolution`, {
      method: "POST",
      body: JSON.stringify({ notes, root_cause_status: rootCauseStatus }),
    });
  }

  public async stopIncident(incidentId: string, reason: string): Promise<Record<string, unknown>> {
    const qs = new URLSearchParams({ reason }).toString();
    return this.request<Record<string, unknown>>(`/incidents/${encodeURIComponent(incidentId)}/stop?${qs}`, {
      method: "POST",
    });
  }

  // --- Actions & Approvals ---
  public async listActions(incidentId?: string): Promise<ActionDetail[]> {
    const qs = incidentId ? `?${new URLSearchParams({ incident_id: incidentId }).toString()}` : "";
    return this.request<ActionDetail[]>(`/actions${qs}`);
  }

  public async getAction(actionId: string): Promise<ActionDetail> {
    return this.request<ActionDetail>(`/actions/${encodeURIComponent(actionId)}`);
  }

  public async evaluateAction(actionId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(`/actions/${encodeURIComponent(actionId)}/evaluate`, {
      method: "POST",
    });
  }

  public async listApprovals(statusFilter?: "pending" | "approved" | "rejected" | "expired"): Promise<ApprovalItem[]> {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    return this.request<ApprovalItem[]>(`/approvals${qs}`);
  }

  public async submitApprovalDecision(
    approvalId: string,
    payload: ApprovalDecisionPayload
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(`/approvals/${encodeURIComponent(approvalId)}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // --- Analytics, Audit & System Killswitch ---
  public async getAnalyticsSummary(): Promise<AnalyticsSummary> {
    return this.request<AnalyticsSummary>("/analytics/summary");
  }

  public async listAuditRecords(incidentId?: string): Promise<AuditRecord[]> {
    const qs = incidentId ? `?${new URLSearchParams({ incident_id: incidentId }).toString()}` : "";
    return this.request<AuditRecord[]>(`/audit${qs}`);
  }

  public async verifyAuditChain(): Promise<AuditVerificationResult> {
    return this.request<AuditVerificationResult>("/audit/verify");
  }

  public async triggerGlobalStop(reason: string): Promise<Record<string, unknown>> {
    const qs = new URLSearchParams({ reason }).toString();
    return this.request<Record<string, unknown>>(`/system/stop?${qs}`, { method: "POST" });
  }

  public async resetGlobalStop(reason = "SRE command center administrative reset"): Promise<Record<string, unknown>> {
    const qs = new URLSearchParams({ reason }).toString();
    return this.request<Record<string, unknown>>(`/system/reset-stop?${qs}`, { method: "POST" });
  }
}

export const apiClient = new ApiClient();

/**
 * Connect to real-time WebSocket stream for a specific incident (`/ws/incidents/{incidentId}`).
 */
export function connectIncidentWebSocket(
  incidentId: string,
  onEvent: (evt: IncidentWebSocketEvent) => void,
  onClose?: () => void
): WebSocket | null {
  if (typeof window === "undefined" || typeof WebSocket === "undefined") {
    return null;
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/incidents/${encodeURIComponent(incidentId)}`;
  const ws = new WebSocket(wsUrl);

  ws.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data) as IncidentWebSocketEvent;
      onEvent(parsed);
    } catch {
      // Ignore malformed frame
    }
  };

  ws.onclose = () => {
    onClose?.();
  };

  return ws;
}
