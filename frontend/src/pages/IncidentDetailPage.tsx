import React, { useEffect, useState } from "react";
import { ArrowLeft, Camera, CheckCircle2, RefreshCw, Shield, Terminal } from "lucide-react";
import {
  ActionDetail,
  AgentReport,
  apiClient,
  ApprovalItem,
  ChangeImpactReport,
  connectIncidentWebSocket,
  ConsolidatedAssessment,
  GeneratedRunbookResponse,
  Incident,
  PostMortemResponse,
  RecallResponse,
  RootCauseCorrelationResult,
  UserRole,
} from "../api/client";
import { ApprovalDecisionResult, ApprovalModal } from "../components/ApprovalModal";
import { EmergencyStop } from "../components/EmergencyStop";
import { IncidentTimeline } from "../components/IncidentTimeline";
import { MemoryProvenance } from "../components/MemoryProvenance";
import { PostMortemViewer } from "../components/PostMortemViewer";

interface IncidentDetailPageProps {
  incidentId: string;
  role: UserRole;
  globalHalted: boolean;
  onGlobalHaltedChange: (halted: boolean) => void;
  onBack: () => void;
}

export const IncidentDetailPage: React.FC<IncidentDetailPageProps> = ({
  incidentId,
  role,
  globalHalted,
  onGlobalHaltedChange,
  onBack,
}) => {
  const [incident, setIncident] = useState<Incident | null>(null);
  const [reports, setReports] = useState<AgentReport[]>([]);
  const [assessment, setAssessment] = useState<ConsolidatedAssessment | null>(null);
  const [memory, setMemory] = useState<RecallResponse | null>(null);
  const [correlation, setCorrelation] = useState<RootCauseCorrelationResult | null>(null);
  const [runbook, setRunbook] = useState<GeneratedRunbookResponse | null>(null);
  const [changeImpact, setChangeImpact] = useState<ChangeImpactReport | null>(null);
  const [postmortem, setPostmortem] = useState<PostMortemResponse | null>(null);
  const [actions, setActions] = useState<ActionDetail[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [liveEventsCount, setLiveEventsCount] = useState(0);
  const [approvalBanner, setApprovalBanner] = useState<ApprovalDecisionResult | null>(null);

  const fetchAllDetails = async () => {
    setLoading(true);
    setError(null);
    try {
      const [inc, reps, assess, mem, corr, rb, impact, pm, acts] = await Promise.all([
        apiClient.getIncident(incidentId),
        apiClient.getIncidentReports(incidentId),
        apiClient.getIncidentAssessment(incidentId),
        apiClient.getIncidentMemory(incidentId),
        apiClient.getIncidentCorrelation(incidentId),
        apiClient.getIncidentRunbook(incidentId),
        apiClient.getIncidentChangeImpact(incidentId),
        apiClient.getIncidentPostmortem(incidentId),
        apiClient.listActions(incidentId),
      ]);

      setIncident(inc);
      setReports(reps);
      setAssessment(assess);
      setMemory(mem);
      setCorrelation(corr);
      setRunbook(rb);
      setChangeImpact(impact);
      setPostmortem(pm);
      setActions(acts);

      if (role !== "viewer") {
        const allApprovals = await apiClient.listApprovals();
        const actionIds = new Set(acts.map((a) => a.id));
        setApprovals(allApprovals.filter((ap) => actionIds.has(ap.action_id)));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch incident workspace");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAllDetails();

    const ws = connectIncidentWebSocket(
      incidentId,
      (evt) => {
        setWsConnected(true);
        setLiveEventsCount((c) => c + 1);
        if (evt.event !== "CONNECTED" && evt.event !== "PONG") {
          fetchAllDetails();
        }
      },
      () => setWsConnected(false)
    );

    return () => {
      ws?.close();
    };
  }, [incidentId, role]);

  const handleEvaluateAction = async (actionId: string) => {
    try {
      await apiClient.evaluateAction(actionId);
      await fetchAllDetails();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Supervisor evaluation failed");
    }
  };

  if (loading && !incident) {
    return <div className="p-8 text-center text-sm font-mono text-cyan-300">Loading incident {incidentId}...</div>;
  }

  if (!incident) {
    return (
      <div className="p-8 text-center space-y-3">
        <p className="text-rose-400 text-sm">{error || "Incident not found"}</p>
        <button onClick={onBack} className="px-3 py-1.5 rounded bg-slate-800 text-xs text-slate-200">
          Back to Incidents
        </button>
      </div>
    );
  }

  const actionsById = new Map(actions.map((a) => [a.id, a]));

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Title */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="space-y-1">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1 text-xs font-mono text-cyan-400 hover:text-cyan-300"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Incident Feed
          </button>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xl font-bold text-white">{incident.title}</h2>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/40">
              {incident.id}
            </span>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-700">
              {incident.service} · {incident.environment}
            </span>
          </div>
          <p className="text-xs text-slate-400">{incident.description}</p>
        </div>

        <button
          onClick={fetchAllDetails}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-200 hover:border-cyan-500/50 self-start"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Sync Telemetry
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/40 border border-rose-500/50 text-xs text-rose-300 font-mono">
          {error}
        </div>
      )}

      {/* Emergency Stop Control */}
      <EmergencyStop
        role={role}
        globalHalted={globalHalted}
        onGlobalHaltedChange={onGlobalHaltedChange}
        incidentId={incident.id}
        incidentState={incident.state}
        onIncidentStopped={fetchAllDetails}
      />

      {/* Lifecycle Timeline, Causal Graph & Specialist Reports */}
      <IncidentTimeline
        currentState={incident.state}
        reports={reports}
        assessment={assessment}
        causalChain={correlation?.causal_chain || []}
        wsConnected={wsConnected}
        liveEventsCount={liveEventsCount}
      />

      {/* Actions, Pre-Action Snapshots (SNP-...), Rollbacks & Approvals */}
      <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <Terminal className="w-4 h-4 text-emerald-400" />
            Remediation Actions & Recovery Snapshots ({actions.length})
          </h3>
          <span className="text-xs font-mono text-slate-400">Enforced by Supervisor (SUP)</span>
        </div>

        {actions.length === 0 ? (
          <p className="text-xs text-slate-500">No remediation actions proposed for this incident.</p>
        ) : (
          <div className="space-y-3">
            {actions.map((act) => (
              <div
                key={act.id}
                className="bg-slate-950/85 border border-slate-800 rounded-xl p-4 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-cyan-300">{act.id}</span>
                    <span className="px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-700/50 text-[11px] font-mono">
                      Proposed by {act.proposed_by}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/40 text-[11px] font-mono">
                      Risk L{act.risk_level}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${
                        act.status === "SUCCEEDED"
                          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                          : act.status === "ROLLED_BACK"
                          ? "bg-rose-500/20 text-rose-300 border-rose-500/50"
                          : "bg-slate-800 text-slate-200 border-slate-700"
                      }`}
                    >
                      {act.status}
                    </span>
                  </div>

                  {act.status === "PROPOSED" && (role === "engineer" || role === "admin") && (
                    <button
                      onClick={() => handleEvaluateAction(act.id)}
                      className="inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-semibold bg-cyan-600 text-white hover:bg-cyan-500"
                    >
                      <Shield className="w-3.5 h-3.5" />
                      Evaluate with Supervisor
                    </button>
                  )}
                </div>

                <div className="text-xs space-y-1">
                  <p className="font-mono text-fuchsia-300">
                    Tool: {act.tool} → [{act.target_resources.join(", ")}]
                  </p>
                  <p className="text-slate-300">{act.rationale}</p>
                  <p className="font-mono text-[11px] text-slate-500 break-all">
                    parameters_hash: {act.parameters_hash}
                  </p>
                </div>

                {/* Recovery Snapshots */}
                {act.recovery_points.length > 0 && (
                  <div className="bg-emerald-950/20 border border-emerald-700/40 rounded-lg p-3 space-y-1.5">
                    <p className="text-[11px] font-mono uppercase text-emerald-300 flex items-center gap-1.5">
                      <Camera className="w-3.5 h-3.5" />
                      Captured Pre-Action Recovery Points
                    </p>
                    {act.recovery_points.map((snp) => (
                      <div key={snp.id} className="text-[11px] font-mono text-emerald-200 flex flex-wrap gap-3">
                        <span className="font-bold">{snp.id}</span>
                        <span>Type: {snp.recovery_type}</span>
                        <span>Resource: {snp.resource_id}</span>
                        <span>Restorable: {snp.verified_restorable ? "YES" : "NO"}</span>
                        <span className="text-slate-400">sha256:{snp.checksum.slice(0, 12)}…</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Pending / Historical Approval Gates */}
      {approvalBanner && (
        <div
          className={`p-4 rounded-xl border text-xs font-mono flex items-center gap-2.5 ${
            approvalBanner.decision === "APPROVED"
              ? "bg-emerald-950/35 border-emerald-500/50 text-emerald-200"
              : "bg-rose-950/35 border-rose-500/50 text-rose-200"
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
          <span>
            Approval {approvalBanner.approval_id} <strong>{approvalBanner.decision}</strong> · Action{" "}
            {approvalBanner.action_id} {"->"} <strong>{approvalBanner.action_status}</strong>
            {approvalBanner.recovery_point_id ? ` · Snapshot ${approvalBanner.recovery_point_id} captured` : ""} ·
            Incident {"->"} <strong>{approvalBanner.incident_state}</strong>
          </span>
        </div>
      )}

      {approvals.length > 0 && (
        <div className="space-y-3">
          {approvals.map((ap) => (
            <ApprovalModal
              key={ap.id}
              approval={ap}
              action={actionsById.get(ap.action_id)}
              role={role}
              onDecisionComplete={(res) => {
                if (res) setApprovalBanner(res);
                fetchAllDetails();
              }}
            />
          ))}
        </div>
      )}

      {/* Hindsight Memory Provenance & Resolution Confirmation */}
      <MemoryProvenance
        incident={incident}
        memory={memory}
        hindsightReflection={correlation?.hindsight_refl_synthesis || null}
        antiPatterns={correlation?.known_anti_patterns || []}
        role={role}
        onResolutionConfirmed={(updated) => {
          setIncident(updated);
          fetchAllDetails();
        }}
      />

      {/* Phase 5 Intelligence Artifacts Viewer */}
      <PostMortemViewer runbook={runbook} changeImpact={changeImpact} postmortem={postmortem} />
    </div>
  );
};
