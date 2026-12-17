import React, { useEffect, useState } from "react";
import { Activity, BarChart3, CheckSquare, FileSearch, Shield, UserCheck } from "lucide-react";
import { apiClient, DependenciesHealthResponse, HealthResponse, UserRole } from "./api/client";
import { EmergencyStop } from "./components/EmergencyStop";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { IncidentDetailPage } from "./pages/IncidentDetailPage";
import { IncidentsPage } from "./pages/IncidentsPage";

type NavTab = "incidents" | "detail" | "approvals" | "analytics";

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("incidents");
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [role, setRole] = useState<UserRole>("engineer");
  const [authReady, setAuthReady] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [deps, setDeps] = useState<DependenciesHealthResponse | null>(null);
  const [globalHalted, setGlobalHalted] = useState(false);

  const switchRole = async (newRole: UserRole) => {
    setRole(newRole);
    try {
      await apiClient.issueRoleToken(`sre_${newRole}`, newRole);
      setAuthReady(true);
    } catch {
      setAuthReady(false);
    }
  };

  useEffect(() => {
    switchRole("engineer");

    Promise.all([apiClient.getHealth(), apiClient.getDependenciesHealth()])
      .then(([h, d]) => {
        setHealth(h);
        setDeps(d);
      })
      .catch(() => {
        setHealth(null);
        setDeps(null);
      });
  }, []);

  const handleOpenIncident = (incidentId: string) => {
    setSelectedIncidentId(incidentId);
    setActiveTab("detail");
  };

  return (
    <div className="min-h-screen bg-[#070913] text-slate-100 font-sans flex flex-col">
      {/* Top Navigation & Telemetry Status Bar */}
      <header className="sticky top-0 z-30 border-b border-cyan-500/20 bg-[#090d1c]/90 backdrop-blur-md px-6 py-3.5">
        <div className="max-w-7xl mx-auto flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          {/* Brand */}
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-cyan-500 to-fuchsia-600 flex items-center justify-center font-bold text-white shadow-[0_0_20px_rgba(34,211,238,0.35)]">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-base tracking-tight text-white">
                Cloud Incident Intelligence & Autonomous Recovery
              </h1>
              <p className="text-[11px] font-mono text-cyan-300/80">
                12-Agent SRE Command Center · ORCH + A01–A10 + SUP
              </p>
            </div>
          </div>

          {/* Health Telemetry, Role Switcher, & Compact Killswitch */}
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono bg-emerald-950/70 text-emerald-300 border border-emerald-500/40">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              API: {health?.status || "Standby"}
            </span>

            <span className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-mono bg-fuchsia-950/60 text-fuchsia-300 border border-fuchsia-500/40">
              Hindsight: {deps?.hindsight_sdk_installed ? "SDK Ready" : "Dual-Bank"}
            </span>

            {/* Interactive RBAC Role Switcher */}
            <div className="flex items-center gap-1.5 bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1">
              <UserCheck className="w-3.5 h-3.5 text-cyan-400" />
              <span className="text-[11px] font-mono text-slate-400">Role:</span>
              <select
                aria-label="Active RBAC Role"
                value={role}
                onChange={(e) => switchRole(e.target.value as UserRole)}
                className="bg-transparent text-xs font-mono font-semibold text-cyan-300 focus:outline-none"
              >
                <option value="engineer" className="bg-slate-900">
                  engineer
                </option>
                <option value="security_approver" className="bg-slate-900">
                  security_approver
                </option>
                <option value="admin" className="bg-slate-900">
                  admin
                </option>
                <option value="viewer" className="bg-slate-900">
                  viewer
                </option>
              </select>
            </div>

            <EmergencyStop
              compact
              role={role}
              globalHalted={globalHalted}
              onGlobalHaltedChange={setGlobalHalted}
            />
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="max-w-7xl mx-auto flex flex-wrap items-center gap-2 mt-3 pt-3 border-t border-slate-800/80">
          <button
            onClick={() => setActiveTab("incidents")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "incidents"
                ? "bg-cyan-500/20 text-cyan-200 border border-cyan-400/50 shadow-[0_0_12px_rgba(34,211,238,0.2)]"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-900"
            }`}
          >
            <Activity className="w-3.5 h-3.5" />
            Incidents
          </button>

          <button
            onClick={() => setActiveTab("detail")}
            disabled={!selectedIncidentId}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition disabled:opacity-35 ${
              activeTab === "detail"
                ? "bg-fuchsia-500/20 text-fuchsia-200 border border-fuchsia-400/50 shadow-[0_0_12px_rgba(232,121,249,0.2)]"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-900"
            }`}
          >
            <FileSearch className="w-3.5 h-3.5" />
            Investigation Detail {selectedIncidentId ? `(${selectedIncidentId})` : ""}
          </button>

          <button
            onClick={() => setActiveTab("approvals")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "approvals"
                ? "bg-amber-500/20 text-amber-200 border border-amber-400/50"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-900"
            }`}
          >
            <CheckSquare className="w-3.5 h-3.5" />
            Approvals Queue
          </button>

          <button
            onClick={() => setActiveTab("analytics")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition ${
              activeTab === "analytics"
                ? "bg-emerald-500/20 text-emerald-200 border border-emerald-400/50"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-900"
            }`}
          >
            <BarChart3 className="w-3.5 h-3.5" />
            SRE Analytics & Audit
          </button>
        </nav>
      </header>

      {/* Global Killswitch Active Banner */}
      {globalHalted && (
        <div className="bg-rose-600/25 border-b border-rose-500 px-6 py-2 text-center text-xs font-mono font-bold text-rose-200">
          GLOBAL EMERGENCY KILLSWITCH ACTIVE — All automated ActionTicket issuance and executor mutations are suspended.
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6">
        {!authReady && (
          <div className="mb-4 px-4 py-2 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-slate-400">
            Initializing session JWT for role <span className="text-cyan-300">{role}</span>...
          </div>
        )}

        {activeTab === "incidents" && (
          <IncidentsPage role={role} onSelectIncident={handleOpenIncident} />
        )}

        {activeTab === "detail" && selectedIncidentId && (
          <IncidentDetailPage
            incidentId={selectedIncidentId}
            role={role}
            globalHalted={globalHalted}
            onGlobalHaltedChange={setGlobalHalted}
            onBack={() => setActiveTab("incidents")}
          />
        )}

        {activeTab === "approvals" && (
          <ApprovalsPage role={role} onOpenIncident={handleOpenIncident} />
        )}

        {activeTab === "analytics" && <AnalyticsPage role={role} />}
      </main>
    </div>
  );
}
