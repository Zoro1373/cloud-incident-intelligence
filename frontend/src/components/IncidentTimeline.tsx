import React from "react";
import { Activity, Bot, CheckCircle2, Cpu, GitBranch, ShieldCheck } from "lucide-react";
import { AgentReport, CausalNode, ConsolidatedAssessment } from "../api/client";

const LIFECYCLE_STATES = [
  "RECEIVED",
  "CLASSIFIED",
  "INVESTIGATING",
  "ASSESSED",
  "PROPOSED",
  "AWAITING_APPROVAL",
  "EXECUTING",
  "VERIFYING",
  "RESOLVED",
  "CLOSED",
];

const LANGGRAPH_NODES = [
  { id: "classify_incident", label: "1. Classify" },
  { id: "recall_and_classify_knowledge", label: "2. Hindsight Recall" },
  { id: "route_specialists", label: "3. Route Specialists" },
  { id: "execute_specialists", label: "4. Parallel A01–A10" },
  { id: "synthesize_assessment", label: "5. Synthesize" },
];

const AGENT_NAMES: Record<string, string> = {
  A01: "Server & VM",
  A02: "Network",
  A03: "Database",
  A04: "Kubernetes",
  A05: "Config & Deploy",
  A06: "Traffic & Quota",
  A07: "Storage",
  A08: "Security",
  A09: "Cascading & Deps",
  A10: "Monitoring & Alerts",
};

interface IncidentTimelineProps {
  currentState: string;
  reports: AgentReport[];
  assessment: ConsolidatedAssessment | null;
  causalChain: CausalNode[];
  wsConnected: boolean;
  liveEventsCount: number;
}

export const IncidentTimeline: React.FC<IncidentTimelineProps> = ({
  currentState,
  reports,
  assessment,
  causalChain,
  wsConnected,
  liveEventsCount,
}) => {
  const activeIdx = LIFECYCLE_STATES.indexOf(currentState);
  const isTerminalAlert = currentState === "HALTED" || currentState === "ESCALATED" || currentState === "ROLLING_BACK";

  return (
    <div className="space-y-6">
      {/* 1. Incident Lifecycle State Stepper */}
      <div className="bg-[#0d1224] border border-cyan-500/20 rounded-xl p-5 shadow-[0_0_25px_rgba(34,211,238,0.06)]">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <Activity className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-slate-100">Incident Lifecycle State Machine</h3>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono border ${
                wsConnected
                  ? "bg-emerald-950/60 text-emerald-300 border-emerald-500/40"
                  : "bg-slate-900 text-slate-400 border-slate-700"
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${wsConnected ? "bg-emerald-400 animate-pulse" : "bg-slate-500"}`} />
              WS {wsConnected ? `Streaming (${liveEventsCount} events)` : "Standby"}
            </span>
            <span
              className={`px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold border ${
                isTerminalAlert
                  ? "bg-rose-950 text-rose-300 border-rose-500/50"
                  : "bg-cyan-950 text-cyan-300 border-cyan-500/40"
              }`}
            >
              {currentState}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-10 gap-2">
          {LIFECYCLE_STATES.map((st, idx) => {
            const passed = activeIdx >= idx;
            const current = st === currentState;
            return (
              <div
                key={st}
                className={`px-2 py-2 rounded-lg border text-center transition ${
                  current
                    ? "bg-cyan-500/20 border-cyan-400 text-cyan-200 shadow-[0_0_12px_rgba(34,211,238,0.25)]"
                    : passed
                    ? "bg-emerald-950/30 border-emerald-700/50 text-emerald-300"
                    : "bg-slate-950/60 border-slate-800 text-slate-500"
                }`}
              >
                <p className="text-[10px] font-mono truncate">{st}</p>
              </div>
            );
          })}
        </div>

        {/* LangGraph 5-Node Pipeline */}
        <div className="mt-4 pt-4 border-t border-slate-800/80">
          <p className="text-[11px] font-mono uppercase tracking-wider text-fuchsia-300/80 mb-2 flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5" />
            LangGraph Orchestrator Pipeline (ORCH)
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
            {LANGGRAPH_NODES.map((node) => {
              const executed = reports.length > 0 || activeIdx >= 2;
              return (
                <div
                  key={node.id}
                  className={`flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium ${
                    executed
                      ? "bg-fuchsia-950/30 border-fuchsia-500/40 text-fuchsia-200"
                      : "bg-slate-950 border-slate-800 text-slate-500"
                  }`}
                >
                  <CheckCircle2 className={`w-3.5 h-3.5 ${executed ? "text-fuchsia-400" : "text-slate-600"}`} />
                  <span>{node.label}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* 2. Multi-Tier Root Cause Causal Chain */}
      {causalChain.length > 0 && (
        <div className="bg-[#0d1224] border border-violet-500/25 rounded-xl p-5">
          <div className="flex items-center gap-2 mb-3">
            <GitBranch className="w-4 h-4 text-violet-400" />
            <h3 className="text-sm font-semibold text-slate-100">Multi-Tier Root-Cause Causal Chain</h3>
          </div>
          <div className="space-y-2.5">
            {causalChain.map((node) => {
              const roleBadge =
                node.role === "ROOT_CAUSE"
                  ? "bg-rose-500/20 text-rose-300 border-rose-500/50"
                  : node.role === "PROPAGATION_HOP"
                  ? "bg-amber-500/20 text-amber-300 border-amber-500/50"
                  : "bg-cyan-500/20 text-cyan-300 border-cyan-500/50";
              return (
                <div
                  key={node.node_id}
                  className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${roleBadge}`}>
                        {node.role}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-700/50 text-[11px] font-mono">
                        {node.agent_id} · {AGENT_NAMES[node.agent_id] || "Specialist"}
                      </span>
                      <span className="text-xs font-mono text-slate-400">{node.service}</span>
                    </div>
                    <p className="text-xs text-slate-200">{node.statement}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="text-xs font-mono text-emerald-400">
                      {Math.round(node.confidence * 100)}% conf
                    </span>
                    {node.evidence_refs.length > 0 && (
                      <p className="text-[10px] font-mono text-slate-500">
                        Refs: {node.evidence_refs.join(", ")}
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 3. Specialist Agent Activity Cards (A01-A10) */}
      <div className="bg-[#0d1224] border border-slate-800 rounded-xl p-5">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              Specialist Diagnostic Agents ({reports.length} Active Reports)
            </h3>
          </div>
          {assessment && (
            <span className="text-xs font-mono text-slate-400">
              {assessment.ranked_causes.length} ranked causes · {assessment.remediation_plan.length} proposed actions
            </span>
          )}
        </div>

        {reports.length === 0 ? (
          <div className="p-6 text-center border border-dashed border-slate-800 rounded-lg text-xs text-slate-500">
            No specialist reports recorded yet for this incident.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {reports.map((rep) => (
              <div
                key={`${rep.agent_id}-${rep.created_at}`}
                className="bg-slate-950/85 border border-slate-800 rounded-xl p-4 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded bg-cyan-500/15 border border-cyan-500/40 text-cyan-300 font-mono text-xs font-bold">
                      {rep.agent_id}
                    </span>
                    <span className="text-sm font-medium text-slate-200">
                      {AGENT_NAMES[rep.agent_id] || "Specialist Agent"}
                    </span>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                      rep.status === "COMPLETE"
                        ? "bg-emerald-950 text-emerald-300 border-emerald-700/50"
                        : "bg-amber-950 text-amber-300 border-amber-700/50"
                    }`}
                  >
                    {rep.status}
                  </span>
                </div>

                {/* Findings with Evidence SHA-256 */}
                <div className="space-y-2">
                  {rep.findings.map((fnd) => (
                    <div key={fnd.id} className="bg-slate-900/80 border border-slate-800/80 rounded-lg p-2.5 space-y-1.5">
                      <div className="flex items-center justify-between text-[10px] font-mono">
                        <span className="text-fuchsia-300">{fnd.kind}</span>
                        <span className="text-emerald-400">{Math.round(fnd.confidence * 100)}%</span>
                      </div>
                      <p className="text-xs text-slate-200 leading-relaxed">{fnd.statement}</p>
                      {fnd.evidence.map((ev, idx) => (
                        <div
                          key={`${fnd.id}-ev-${idx}`}
                          className="flex flex-wrap items-center gap-1.5 text-[10px] font-mono text-slate-400 bg-slate-950 px-2 py-1 rounded border border-slate-800"
                        >
                          <ShieldCheck className="w-3 h-3 text-cyan-400 shrink-0" />
                          <span className="text-cyan-300">{ev.tool_call_id}</span>
                          <span className="text-slate-600">·</span>
                          <span className="truncate max-w-[200px]" title={ev.excerpt_sha256}>
                            sha256:{ev.excerpt_sha256.slice(0, 12)}…
                          </span>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>

                {rep.could_not_verify.length > 0 && (
                  <p className="text-[11px] font-mono text-amber-400/90">
                    Could not verify: {rep.could_not_verify.join(", ")}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
