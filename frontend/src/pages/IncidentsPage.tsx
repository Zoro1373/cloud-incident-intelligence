import React, { useEffect, useState } from "react";
import { AlertCircle, ArrowRight, Plus, RefreshCw, Zap } from "lucide-react";
import { apiClient, Incident, IncidentCreatePayload, UserRole } from "../api/client";

interface IncidentsPageProps {
  role: UserRole;
  onSelectIncident: (incidentId: string) => void;
}

const SCENARIO_PRESETS: Array<{ label: string; badge: string; payload: IncidentCreatePayload }> = [
  {
    label: "Scenario 1: Known DB Pool Exhaustion",
    badge: "KNOWN · database,config",
    payload: {
      title: "PostgreSQL Connection Pool Exhaustion on checkout-api",
      description:
        "HTTP 503 Service Unavailable on /checkout endpoint; FATAL remaining connection slots reserved; DB_POOL_MAX lowered in deploy 7f3a.",
      cloud_provider: "k8s-sim",
      service: "checkout-api",
      environment: "staging",
      severity_hint: "SEV2",
      categories: ["database", "config"],
    },
  },
  {
    label: "Scenario 2: Unknown K8s CNI / OOM Fault",
    badge: "UNKNOWN · kubernetes,network",
    payload: {
      title: "Calico CNI BGP tunnel dropped & CrashLoopBackOff on kube-system",
      description:
        "Novel BGP peering failure and container exit code 137 OOMKilled events across ingress worker nodes.",
      cloud_provider: "k8s-sim",
      service: "kube-system",
      environment: "staging",
      severity_hint: "SEV1",
      categories: ["kubernetes", "network"],
    },
  },
  {
    label: "Scenario 3: Cascading Retry Storm",
    badge: "MULTI-AGENT · database,cascading,traffic",
    payload: {
      title: "Cascading Retry Storm & Latency Spike across checkout-api and cart-service",
      description:
        "High p99 latency, HPA maxReplicas saturated at 10/10, and client retry amplification overloading postgres-db.",
      cloud_provider: "k8s-sim",
      service: "checkout-api",
      environment: "staging",
      severity_hint: "SEV1",
      categories: ["database", "cascading", "traffic"],
    },
  },
  {
    label: "Scenario 4: L2 Approval & Snapshot Rollout Undo",
    badge: "L2 APPROVAL · config",
    payload: {
      title: "Faulty ConfigMap deployment revision 7f3a on checkout-api",
      description: "Requires pre-action STATE_EXPORT snapshot and Level 2 Engineer approval before rollout undo.",
      cloud_provider: "k8s-sim",
      service: "checkout-api",
      environment: "staging",
      severity_hint: "SEV2",
      categories: ["config"],
    },
  },
  {
    label: "Scenario 5: Failed Change Auto-Rollback",
    badge: "ROLLBACK DEMO · storage,database",
    payload: {
      title: "Volume I/O saturation and storage regression risk on postgres-db",
      description:
        "PVC disk usage at 98.4% with block I/O errors; post-action verification triggers automated snapshot rollback on regression.",
      cloud_provider: "k8s-sim",
      service: "postgres-db",
      environment: "staging",
      severity_hint: "SEV2",
      categories: ["storage", "database"],
    },
  },
];

export const IncidentsPage: React.FC<IncidentsPageProps> = ({ role, onSelectIncident }) => {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [showCreateModal, setShowCreateModal] = useState(false);

  const [form, setForm] = useState<IncidentCreatePayload>({
    title: "",
    description: "",
    cloud_provider: "k8s-sim",
    service: "checkout-api",
    environment: "staging",
    severity_hint: "SEV2",
    categories: ["database"],
  });
  const [categoryInput, setCategoryInput] = useState("database,config");

  const loadIncidents = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiClient.listIncidents({
        severity: severityFilter || undefined,
        state: stateFilter || undefined,
      });
      setIncidents(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incidents");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents();
  }, [severityFilter, stateFilter]);

  const submitIncidentPayload = async (payload: IncidentCreatePayload) => {
    setSubmitting(true);
    setError(null);
    try {
      const created = await apiClient.createIncident(payload);
      await loadIncidents();
      onSelectIncident(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit incident");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const categories = categoryInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    setShowCreateModal(false);
    await submitIncidentPayload({ ...form, categories });
  };

  const canCreate = role === "engineer" || role === "admin";

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white">Incident Command Feed</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Submit custom incidents or launch reproducible hackathon scenarios across the 12-agent fleet.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadIncidents}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-300 hover:border-cyan-500/50 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            onClick={() => setShowCreateModal(true)}
            disabled={!canCreate || submitting}
            title={!canCreate ? "Switch role to engineer or admin to submit incidents" : "Submit new incident"}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-gradient-to-r from-cyan-500 to-fuchsia-600 text-white shadow-[0_0_18px_rgba(34,211,238,0.3)] hover:brightness-110 disabled:opacity-40 transition"
          >
            <Plus className="w-3.5 h-3.5" />
            Submit Incident
          </button>
        </div>
      </div>

      {/* One-Click Hackathon Scenario Presets */}
      <div className="bg-[#0d1224] border border-fuchsia-500/25 rounded-xl p-4 space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-xs font-mono uppercase tracking-wider text-fuchsia-300 flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5" />
            One-Click Hackathon Scenario Presets
          </p>
          {!canCreate && (
            <span className="text-[11px] font-mono text-amber-300">
              Switch role to engineer/admin to launch scenarios
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-2.5">
          {SCENARIO_PRESETS.map((preset) => (
            <button
              key={preset.label}
              disabled={!canCreate || submitting}
              onClick={() => submitIncidentPayload(preset.payload)}
              className="text-left bg-slate-950/85 hover:bg-slate-900 border border-slate-800 hover:border-fuchsia-500/50 rounded-lg p-3 transition disabled:opacity-40 group"
            >
              <span className="inline-block px-1.5 py-0.5 rounded text-[10px] font-mono bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/30 mb-1.5">
                {preset.badge}
              </span>
              <p className="text-xs font-semibold text-slate-200 group-hover:text-cyan-300 transition">
                {preset.label}
              </p>
            </button>
          ))}
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 bg-[#0d1224] border border-slate-800 rounded-xl p-3">
        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
        >
          <option value="">All Severities</option>
          <option value="SEV1">SEV1 (Critical)</option>
          <option value="SEV2">SEV2 (High)</option>
          <option value="SEV3">SEV3 (Medium)</option>
          <option value="SEV4">SEV4 (Low)</option>
        </select>

        <select
          value={stateFilter}
          onChange={(e) => setStateFilter(e.target.value)}
          className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
        >
          <option value="">All Lifecycle States</option>
          <option value="PROPOSED">PROPOSED</option>
          <option value="AWAITING_APPROVAL">AWAITING_APPROVAL</option>
          <option value="RESOLVED">RESOLVED</option>
          <option value="CLOSED">CLOSED</option>
          <option value="HALTED">HALTED</option>
        </select>

        <span className="text-xs font-mono text-slate-400 ml-auto">{incidents.length} incidents</span>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-500/50 text-xs text-rose-300 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Incident List */}
      <div className="space-y-3">
        {incidents.length === 0 && !loading ? (
          <div className="bg-[#0d1224] border border-dashed border-slate-800 rounded-xl p-10 text-center text-slate-400 text-sm">
            No incidents ingested yet. Click a scenario preset above or submit a custom incident to watch ORCH and A01–A10 investigate.
          </div>
        ) : (
          incidents.map((inc) => (
            <div
              key={inc.id}
              onClick={() => onSelectIncident(inc.id)}
              className="bg-[#0d1224] border border-slate-800 hover:border-cyan-500/50 rounded-xl p-4 cursor-pointer transition flex flex-col md:flex-row md:items-center justify-between gap-4 group"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-cyan-300">{inc.id}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${
                      inc.severity === "SEV1"
                        ? "bg-rose-500/20 text-rose-300 border-rose-500/50"
                        : inc.severity === "SEV2"
                        ? "bg-amber-500/20 text-amber-300 border-amber-500/50"
                        : "bg-cyan-500/15 text-cyan-300 border-cyan-500/40"
                    }`}
                  >
                    {inc.severity}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-900 border border-slate-700 text-slate-200">
                    {inc.state}
                  </span>
                  {inc.knowledge_class && (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/40">
                      {inc.knowledge_class}
                    </span>
                  )}
                  <span className="text-xs font-mono text-slate-400">
                    {inc.service} ({inc.environment})
                  </span>
                </div>
                <h3 className="text-sm font-semibold text-white group-hover:text-cyan-200 transition">
                  {inc.title}
                </h3>
                <p className="text-xs text-slate-400 line-clamp-1">{inc.description}</p>
              </div>

              <div className="flex items-center gap-3 shrink-0">
                <span className="text-[11px] font-mono text-slate-500">
                  {new Date(inc.created_at).toLocaleString()}
                </span>
                <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-cyan-400 group-hover:translate-x-0.5 transition" />
              </div>
            </div>
          ))
        )}
      </div>

      {/* Custom Submission Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <form
            onSubmit={handleCustomSubmit}
            className="bg-[#0d1224] border border-cyan-500/40 rounded-xl max-w-lg w-full p-6 space-y-4 shadow-2xl"
          >
            <h3 className="text-base font-bold text-white">Submit New Infrastructure Incident</h3>

            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Title</label>
                <input
                  required
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  placeholder="e.g., Checkout API 503s due to DB pool saturation"
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1">Description / Observed Errors</label>
                <textarea
                  required
                  rows={3}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Detailed symptoms, logs, and error codes..."
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-400 mb-1">Service</label>
                  <input
                    required
                    value={form.service}
                    onChange={(e) => setForm({ ...form, service: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Severity Hint</label>
                  <select
                    value={form.severity_hint}
                    onChange={(e) =>
                      setForm({ ...form, severity_hint: e.target.value as IncidentCreatePayload["severity_hint"] })
                    }
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
                  >
                    <option value="SEV1">SEV1</option>
                    <option value="SEV2">SEV2</option>
                    <option value="SEV3">SEV3</option>
                    <option value="SEV4">SEV4</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-400 mb-1">Environment</label>
                  <select
                    value={form.environment}
                    onChange={(e) => setForm({ ...form, environment: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
                  >
                    <option value="dev">dev</option>
                    <option value="staging">staging</option>
                    <option value="prod">prod</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Categories (comma-separated)</label>
                  <input
                    value={categoryInput}
                    onChange={(e) => setCategoryInput(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
                  />
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-300"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-2 rounded-lg text-xs font-semibold bg-cyan-600 text-white hover:bg-cyan-500"
              >
                {submitting ? "Investigating..." : "Trigger Multi-Agent Investigation"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
