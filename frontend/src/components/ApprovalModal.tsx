import React, { useState } from "react";
import { Check, CheckCircle2, Lock, ShieldAlert, X } from "lucide-react";
import { ActionDetail, apiClient, ApprovalItem, UserRole } from "../api/client";

export interface ApprovalDecisionResult {
  approval_id?: string;
  incident_id?: string;
  decision?: string;
  action_id?: string;
  action_status?: string;
  incident_state?: string;
  recovery_point_id?: string | null;
  [key: string]: unknown;
}

interface ApprovalModalProps {
  approval: ApprovalItem;
  action?: ActionDetail;
  role: UserRole;
  onDecisionComplete: (result?: ApprovalDecisionResult) => void;
  onClose?: () => void;
}

export const ApprovalModal: React.FC<ApprovalModalProps> = ({
  approval,
  action,
  role,
  onDecisionComplete,
  onClose,
}) => {
  const [comment, setComment] = useState("Reviewed diagnostic evidence and pre-action recovery plan.");
  const [confirmResource, setConfirmResource] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultMsg, setResultMsg] = useState<string | null>(null);

  const riskLevel = action?.risk_level ?? 2;
  const isL3 = riskLevel >= 3;
  const targetResource = action?.target_resources?.[0] || "unknown-resource";
  const hasSnapshot = (action?.recovery_points?.length ?? 0) > 0;
  const roleAllowed = isL3
    ? role === "security_approver" || role === "admin"
    : role === "engineer" || role === "security_approver" || role === "admin";

  const handleDecision = async (decision: "APPROVED" | "REJECTED") => {
    setSubmitting(true);
    setError(null);
    setResultMsg(null);
    try {
      const resp = (await apiClient.submitApprovalDecision(approval.id, {
        decision,
        comment,
        parameters_hash: approval.parameters_hash,
        confirm_resource_name: isL3 && decision === "APPROVED" ? confirmResource : undefined,
      })) as ApprovalDecisionResult;
      const snapLabel = resp.recovery_point_id ? ` · Snapshot ${resp.recovery_point_id}` : "";
      setResultMsg(
        `Decision '${decision}' processed: Action ${resp.action_id || approval.action_id} -> ${
          resp.action_status || "UPDATED"
        }${snapLabel} · Incident -> ${resp.incident_state || "UPDATED"}`
      );
      onDecisionComplete(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit decision");
      onDecisionComplete();
    } finally {
      setSubmitting(false);
    }
  };

  const decisionLabel = approval.decision || "PENDING";
  const decisionBadgeClass =
    decisionLabel === "APPROVED"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
      : decisionLabel === "REJECTED" || decisionLabel === "EXPIRED"
      ? "bg-rose-500/20 text-rose-300 border-rose-500/50"
      : "bg-slate-800 text-cyan-300 border-slate-700";

  return (
    <div
      className={`bg-[#0d1224] border rounded-xl p-5 space-y-4 ${
        decisionLabel === "APPROVED"
          ? "border-emerald-500/50 shadow-[0_0_24px_rgba(16,185,129,0.14)]"
          : decisionLabel === "REJECTED" || decisionLabel === "EXPIRED"
          ? "border-rose-500/40"
          : "border-amber-500/40 shadow-[0_0_24px_rgba(245,158,11,0.12)]"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-amber-500/15 border border-amber-500/40 text-amber-300">
            <Lock className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-semibold text-slate-100">Approval Gate: {approval.id}</h4>
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${
                  isL3
                    ? "bg-rose-500/20 text-rose-300 border-rose-500/50"
                    : "bg-amber-500/20 text-amber-300 border-amber-500/50"
                }`}
              >
                RISK LEVEL {riskLevel}
              </span>
              <span className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${decisionBadgeClass}`}>
                {decisionLabel}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Action <span className="font-mono text-cyan-300">{approval.action_id}</span>
              {action ? ` · Tool: ${action.tool}` : ""}
              {approval.expires_at ? ` · Expires: ${new Date(approval.expires_at).toLocaleTimeString()}` : ""}
            </p>
          </div>
        </div>
        {onClose && (
          <button onClick={onClose} className="text-slate-400 hover:text-slate-200 p-1">
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Target Resources & Cryptographic Parameter Hash */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
        <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 space-y-1">
          <p className="text-[11px] font-mono text-slate-400 uppercase">Target Resources</p>
          <p className="font-mono text-cyan-200">
            {action?.target_resources?.join(", ") || "Evaluated via Supervisor"}
          </p>
          <p className="text-[11px] font-mono text-slate-400 pt-1">
            Recovery Mechanism:{" "}
            <span className="text-emerald-300">{action?.recovery_mechanism || "STATE_EXPORT"}</span>
            {hasSnapshot && " · Pre-Action Snapshot Ready"}
          </p>
        </div>

        <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 space-y-1">
          <p className="text-[11px] font-mono text-slate-400 uppercase">TOCTOU Parameters Hash (SHA-256)</p>
          <p className="font-mono text-[11px] text-fuchsia-300 break-all">{approval.parameters_hash}</p>
        </div>
      </div>

      {action?.rationale && (
        <p className="text-xs text-slate-300 bg-slate-950/50 border border-slate-800/80 rounded-lg px-3 py-2">
          <strong>Rationale:</strong> {action.rationale}
        </p>
      )}

      {/* L3 Safeguard Input */}
      {isL3 && (!approval.decision || approval.decision === "PENDING") && (
        <div className="bg-rose-950/30 border border-rose-500/40 rounded-lg p-3 space-y-2">
          <p className="text-xs font-semibold text-rose-200 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            Level 3 High-Impact Safeguard: Requires <code>security_approver</code> or <code>admin</code> role
          </p>
          <label className="block text-[11px] text-rose-300">
            Type exact target resource (<code className="text-white">{targetResource}</code>) to confirm:
          </label>
          <input
            type="text"
            value={confirmResource}
            onChange={(e) => setConfirmResource(e.target.value)}
            placeholder={targetResource}
            className="w-full bg-slate-950 border border-rose-500/50 rounded-lg px-3 py-1.5 text-xs font-mono text-white focus:outline-none focus:border-rose-400"
          />
        </div>
      )}

      {resultMsg && (
        <div className="bg-emerald-950/35 border border-emerald-500/45 rounded-lg p-3 text-xs font-mono text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
          <span className="break-all">{resultMsg}</span>
        </div>
      )}

      {decisionLabel !== "PENDING" && !resultMsg && (
        <div
          className={`rounded-lg p-3 text-xs font-mono flex flex-wrap items-center justify-between gap-2 border ${
            decisionLabel === "APPROVED"
              ? "bg-emerald-950/25 border-emerald-500/40 text-emerald-300"
              : "bg-rose-950/25 border-rose-500/40 text-rose-300"
          }`}
        >
          <span>
            Status: <strong>{decisionLabel}</strong>
            {approval.approver_user ? ` by ${approval.approver_user}` : ""}
            {action ? ` · Action: ${action.status}` : ""}
            {action?.recovery_points?.[0]?.id ? ` · Snapshot: ${action.recovery_points[0].id}` : ""}
          </span>
          {approval.decided_at && (
            <span className="text-[11px] text-slate-400">
              {new Date(approval.decided_at).toLocaleString()}
            </span>
          )}
        </div>
      )}

      {(!approval.decision || approval.decision === "PENDING") && (
        <div className="space-y-3">
          <input
            type="text"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Approver rationale comment..."
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
          />

          {!roleAllowed && (
            <p className="text-xs text-amber-300 font-mono">
              Current role ({role}) cannot approve Risk Level {riskLevel}. Switch role in the top bar.
            </p>
          )}

          {error && <p className="text-xs text-rose-400 font-mono">{error}</p>}

          <div className="flex items-center justify-end gap-2">
            <button
              onClick={() => handleDecision("REJECTED")}
              disabled={submitting || !roleAllowed}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-rose-950/60 text-rose-300 border border-rose-500/50 hover:bg-rose-900/60 disabled:opacity-40 transition"
            >
              <X className="w-3.5 h-3.5" />
              Reject Action
            </button>
            <button
              onClick={() => handleDecision("APPROVED")}
              disabled={submitting || !roleAllowed}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500 shadow-[0_0_16px_rgba(16,185,129,0.35)] disabled:opacity-40 transition"
            >
              <Check className="w-3.5 h-3.5" />
              {submitting ? "Executing Signed Ticket..." : "Approve & Capture Snapshot"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
