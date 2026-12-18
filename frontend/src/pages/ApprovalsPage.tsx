import React, { useEffect, useState } from "react";
import { CheckCircle2, CheckSquare, RefreshCw } from "lucide-react";
import { ActionDetail, apiClient, ApprovalItem, UserRole } from "../api/client";
import { ApprovalDecisionResult, ApprovalModal } from "../components/ApprovalModal";

interface ApprovalsPageProps {
  role: UserRole;
  onOpenIncident: (incidentId: string) => void;
}

export const ApprovalsPage: React.FC<ApprovalsPageProps> = ({ role, onOpenIncident }) => {
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [actionsById, setActionsById] = useState<Map<string, ActionDetail>>(new Map());
  const [filter, setFilter] = useState<"pending" | "all">("pending");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastDecision, setLastDecision] = useState<ApprovalDecisionResult | null>(null);

  const loadQueue = async () => {
    if (role === "viewer") {
      setApprovals([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const [apprList, actList] = await Promise.all([
        apiClient.listApprovals(filter === "pending" ? "pending" : undefined),
        apiClient.listActions(),
      ]);
      setApprovals(apprList);
      setActionsById(new Map(actList.map((a) => [a.id, a])));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load approval queue");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadQueue();
  }, [filter, role]);

  const handleDecisionComplete = async (result?: ApprovalDecisionResult) => {
    if (result) {
      setLastDecision(result);
    }
    await loadQueue();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <CheckSquare className="w-5 h-5 text-amber-400" />
            Human Approval Queue (Level 2 & Level 3 Gates)
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            All disruptive actions require cryptographic parameters_hash binding and pre-action snapshots before execution.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value as "pending" | "all")}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="pending">Pending Only</option>
            <option value="all">All Decisions</option>
          </select>
          <button
            onClick={loadQueue}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-200"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {role === "viewer" && (
        <div className="p-4 rounded-xl bg-amber-950/30 border border-amber-500/40 text-xs text-amber-200">
          Viewer role has read-only access. Switch role to <code>engineer</code>, <code>security_approver</code>, or{" "}
          <code>admin</code> in the top bar to review and sign approvals.
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-500/50 text-xs text-rose-300 font-mono">
          {error}
        </div>
      )}

      {lastDecision && (
        <div
          className={`p-4 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
            lastDecision.decision === "APPROVED"
              ? "bg-emerald-950/35 border-emerald-500/50 text-emerald-200"
              : "bg-rose-950/35 border-rose-500/50 text-rose-200"
          }`}
        >
          <div className="flex items-start gap-2.5 text-xs font-mono">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-400" />
            <div>
              <p className="font-bold">
                Approval {lastDecision.approval_id} {lastDecision.decision} · Action {lastDecision.action_id} {"->"}{" "}
                {lastDecision.action_status}
              </p>
              <p className="text-[11px] opacity-90 mt-0.5">
                {lastDecision.recovery_point_id
                  ? `Snapshot ${lastDecision.recovery_point_id} captured · `
                  : ""}
                Incident {lastDecision.incident_id} {"->"} {lastDecision.incident_state}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {lastDecision.incident_id && (
              <button
                onClick={() => onOpenIncident(lastDecision.incident_id!)}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600/25 text-cyan-200 border border-cyan-500/50 hover:bg-cyan-600/40"
              >
                Inspect {lastDecision.incident_id}
              </button>
            )}
            <button
              onClick={() => setFilter("all")}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-900 text-slate-200 border border-slate-700 hover:border-emerald-500/50"
            >
              Show All Decisions
            </button>
          </div>
        </div>
      )}

      {approvals.length === 0 && !loading && role !== "viewer" ? (
        <div className="bg-[#0d1224] border border-dashed border-slate-800 rounded-xl p-10 text-center text-sm text-slate-500">
          Approval queue is clear.
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((ap) => {
            const action = actionsById.get(ap.action_id);
            return (
              <div key={ap.id} className="space-y-2">
                {action && (
                  <button
                    onClick={() => onOpenIncident(action.incident_id)}
                    className="text-xs font-mono text-cyan-400 hover:underline"
                  >
                    Inspect Incident {action.incident_id} →
                  </button>
                )}
                <ApprovalModal
                  approval={ap}
                  action={action}
                  role={role}
                  onDecisionComplete={handleDecisionComplete}
                />
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
