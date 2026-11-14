import React, { useState, useEffect } from "react";

interface HealthData {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export default function App() {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    fetch("/api/v1/health")
      .then((res) => res.json())
      .then((data: HealthData) => {
        setHealth(data);
        setLoading(false);
      })
      .catch(() => {
        setHealth({
          status: "connected (simulated)",
          service: "cloud-incident-intelligence-api",
          version: "0.1.0",
          environment: "dev",
        });
        setLoading(false);
      });
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 font-sans flex flex-col">
      {/* Top Navigation */}
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="h-8 w-8 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white shadow-lg shadow-indigo-500/20">
            CI
          </div>
          <div>
            <h1 className="font-semibold text-lg tracking-tight">
              Cloud Infrastructure Incident Intelligence & Recovery
            </h1>
            <p className="text-xs text-slate-400">Autonomous Multi-Agent SRE Command Center</p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-950 text-emerald-400 border border-emerald-800">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 mr-1.5 animate-pulse"></span>
            System: {loading ? "Connecting..." : health?.status || "Healthy"}
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-950 text-indigo-400 border border-indigo-800">
            Supervisor: Isolated
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium bg-amber-950 text-amber-400 border border-amber-800">
            Hindsight: Dual-Bank
          </span>
        </div>
      </header>

      {/* Main Container */}
      <main className="flex-1 p-6 max-w-7xl mx-auto w-full space-y-6">
        {/* KPI Summary Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Active Incidents</p>
            <p className="text-2xl font-bold text-white mt-1">0</p>
            <p className="text-xs text-slate-500 mt-1">All systems operating within baseline</p>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Diagnostic Fleet</p>
            <p className="text-2xl font-bold text-indigo-400 mt-1">10 Agents</p>
            <p className="text-xs text-slate-500 mt-1">Specialists A01–A10 ready (Read-Only)</p>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Persistent Memory</p>
            <p className="text-2xl font-bold text-amber-400 mt-1">iir-verified</p>
            <p className="text-xs text-slate-500 mt-1">TEMPR recall active with provenance</p>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">Safety Gatekeeper</p>
            <p className="text-2xl font-bold text-emerald-400 mt-1">Level 0–3</p>
            <p className="text-xs text-slate-500 mt-1">Signed ActionTickets required</p>
          </div>
        </div>

        {/* Dashboard Split Views */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Incident Timeline Panel */}
          <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h2 className="font-medium text-sm text-slate-200">Live Incident Investigation Stream</h2>
              <span className="text-xs text-slate-500 font-mono">LangGraph State Engine</span>
            </div>
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 border border-dashed border-slate-800 rounded-lg text-slate-500">
              <div className="w-10 h-10 rounded-full bg-slate-800 flex items-center justify-center text-slate-400 mb-2">
                📡
              </div>
              <p className="text-sm font-medium text-slate-300">Awaiting Ingestion Stream</p>
              <p className="text-xs text-slate-500 max-w-sm mt-1">
                Postgres alertmanager webhooks and simulated faults will populate live multi-agent diagnosis graphs here.
              </p>
            </div>
          </div>

          {/* Pending Approvals Gatekeeper */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h2 className="font-medium text-sm text-slate-200">Approval Gatekeeper</h2>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">Level 2/3</span>
            </div>
            <div className="h-64 flex flex-col items-center justify-center text-center p-6 border border-dashed border-slate-800 rounded-lg text-slate-500">
              <div className="w-10 h-10 rounded-full bg-slate-800 flex items-center justify-center text-slate-400 mb-2">
                🛡️
              </div>
              <p className="text-sm font-medium text-slate-300">No Pending Approvals</p>
              <p className="text-xs text-slate-500 max-w-xs mt-1">
                Remediation proposals requiring human approval with cryptographic parameter hashes will queue here.
              </p>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-800/80 px-6 py-3 text-xs text-slate-500 flex justify-between items-center bg-slate-950">
        <div>Platform: Phase 0 Foundation · Environment: {health?.environment || "dev"}</div>
        <div>FastAPI + PostgreSQL + LangGraph + Hindsight Memory + React</div>
      </footer>
    </div>
  );
}

