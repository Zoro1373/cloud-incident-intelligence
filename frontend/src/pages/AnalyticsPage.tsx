import React, { useEffect, useState } from "react";
import { BarChart3, Brain, RefreshCw, ShieldCheck } from "lucide-react";
import {
  AnalyticsSummary,
  apiClient,
  AuditRecord,
  AuditVerificationResult,
  UserRole,
} from "../api/client";

interface AnalyticsPageProps {
  role: UserRole;
}

export const AnalyticsPage: React.FC<AnalyticsPageProps> = ({ role }) => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [auditRecords, setAuditRecords] = useState<AuditRecord[]>([]);
  const [auditVerification, setAuditVerification] = useState<AuditVerificationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getAnalyticsSummary();
      setSummary(data);

      if (role === "security_approver" || role === "admin") {
        const [records, verify] = await Promise.all([
          apiClient.listAuditRecords(),
          apiClient.verifyAuditChain(),
        ]);
        setAuditRecords(records.slice(-15).reverse());
        setAuditVerification(verify);
      } else {
        setAuditRecords([]);
        setAuditVerification(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load SRE analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, [role]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-cyan-400" />
            SRE Telemetry, MTTR & Cryptographic Audit Chain
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Real-time operational metrics aggregated across incidents, specialist agents, snapshots, and Hindsight memory.
          </p>
        </div>

        <button
          onClick={loadAnalytics}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-200"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh Metrics
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-500/50 text-xs text-rose-300 font-mono">
          {error}
        </div>
      )}

      {summary && (
        <>
          {/* KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="bg-[#0d1224] border border-cyan-500/25 rounded-xl p-4">
              <p className="text-[11px] font-mono text-slate-400 uppercase">Total Incidents</p>
              <p className="text-2xl font-bold text-white mt-1 tabular-nums">{summary.total_incidents}</p>
              <p className="text-xs text-cyan-300 mt-1">
                {summary.open_incidents} open · {summary.resolved_or_closed_incidents} resolved
              </p>
            </div>

            <div className="bg-[#0d1224] border border-emerald-500/25 rounded-xl p-4">
              <p className="text-[11px] font-mono text-slate-400 uppercase">Estimated MTTR</p>
              <p className="text-2xl font-bold text-emerald-400 mt-1 tabular-nums">
                {summary.estimated_mttr_seconds.toFixed(2)}s
              </p>
              <p className="text-xs text-slate-400 mt-1">Across resolved & closed incidents</p>
            </div>

            <div className="bg-[#0d1224] border border-fuchsia-500/25 rounded-xl p-4">
              <p className="text-[11px] font-mono text-slate-400 uppercase">Verified Memories</p>
              <p className="text-2xl font-bold text-fuchsia-300 mt-1 tabular-nums">
                {summary.verified_memories_retained}
              </p>
              <p className="text-xs text-slate-400 mt-1">Promoted to iir-verified bank</p>
            </div>

            <div className="bg-[#0d1224] border border-amber-500/25 rounded-xl p-4">
              <p className="text-[11px] font-mono text-slate-400 uppercase">Snapshots & Rollbacks</p>
              <p className="text-2xl font-bold text-amber-300 mt-1 tabular-nums">
                {summary.total_recovery_points_captured} / {summary.actions_rolled_back}
              </p>
              <p className="text-xs text-slate-400 mt-1">Captured SNPs / Auto-Rollbacks</p>
            </div>

            <div className="bg-[#0d1224] border border-emerald-500/30 rounded-xl p-4">
              <p className="text-[11px] font-mono text-slate-400 uppercase">SHA-256 Audit Chain</p>
              <p
                className={`text-2xl font-bold mt-1 ${
                  summary.audit_chain_valid ? "text-emerald-400" : "text-rose-400"
                }`}
              >
                {summary.audit_chain_valid ? "VALID" : "TAMPERED"}
              </p>
              <p className="text-xs text-slate-400 mt-1 tabular-nums">
                {summary.audit_records_count} immutable blocks
              </p>
            </div>
          </div>

          {/* Distributions */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5 space-y-3">
              <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
                <Brain className="w-4 h-4 text-fuchsia-400" />
                Hindsight Knowledge Class Breakdown
              </h3>
              <div className="grid grid-cols-3 gap-3 text-center">
                {(["KNOWN", "RELATED", "UNKNOWN"] as const).map((kc) => (
                  <div key={kc} className="bg-slate-950/80 border border-slate-800 rounded-lg p-3">
                    <p className="text-[11px] font-mono text-slate-400">{kc}</p>
                    <p className="text-xl font-bold text-cyan-300 mt-1 tabular-nums">
                      {summary.by_knowledge_class[kc] || 0}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5 space-y-3">
              <h3 className="text-sm font-semibold text-slate-100">Severity Distribution</h3>
              <div className="grid grid-cols-4 gap-3 text-center">
                {(["SEV1", "SEV2", "SEV3", "SEV4"] as const).map((sev) => (
                  <div key={sev} className="bg-slate-950/80 border border-slate-800 rounded-lg p-3">
                    <p className="text-[11px] font-mono text-slate-400">{sev}</p>
                    <p className="text-xl font-bold text-white mt-1 tabular-nums">
                      {summary.by_severity[sev] || 0}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Specialist Fleet Telemetry */}
          <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="text-sm font-semibold text-slate-100">Specialist Diagnostic Fleet Activity (A01–A10)</h3>
            {summary.specialist_activity.length === 0 ? (
              <p className="text-xs text-slate-500">No specialist diagnostic reports recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400 font-mono">
                    <tr>
                      <th className="py-2 pr-4">Agent ID</th>
                      <th className="py-2 pr-4">Reports Compiled</th>
                      <th className="py-2">Average Finding Confidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {summary.specialist_activity.map((sp) => (
                      <tr key={sp.agent_id}>
                        <td className="py-2 pr-4 font-mono font-bold text-cyan-300">{sp.agent_id}</td>
                        <td className="py-2 pr-4 tabular-nums text-slate-200">{sp.reports_count}</td>
                        <td className="py-2 tabular-nums text-emerald-400">
                          {Math.round(sp.avg_confidence * 100)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {/* Cryptographic Audit Log Section */}
      <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            Tamper-Evident SHA-256 Hash Chain Explorer
          </h3>
          {auditVerification && (
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-mono border ${
                auditVerification.valid
                  ? "bg-emerald-950 text-emerald-300 border-emerald-600/50"
                  : "bg-rose-950 text-rose-300 border-rose-600/50"
              }`}
            >
              Verified {auditVerification.total_records} Blocks · Integrity:{" "}
              {auditVerification.valid ? "PASS" : "FAILED"}
            </span>
          )}
        </div>

        {role !== "security_approver" && role !== "admin" ? (
          <p className="text-xs text-slate-400">
            Switch role to <code>security_approver</code> or <code>admin</code> to inspect raw audit chain blocks.
          </p>
        ) : auditRecords.length === 0 ? (
          <p className="text-xs text-slate-500">No audit records recorded yet.</p>
        ) : (
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {auditRecords.map((rec) => (
              <div
                key={rec.seq}
                className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 text-[11px] font-mono space-y-1"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-cyan-300 font-bold">
                    #{rec.seq} · {rec.event_type}
                  </span>
                  <span className="text-slate-400">
                    actor: {rec.actor} {rec.incident_id ? `· ${rec.incident_id}` : ""}
                  </span>
                </div>
                <p className="text-slate-500 truncate">
                  hash: <span className="text-emerald-400">{rec.hash}</span>
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
