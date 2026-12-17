import React, { useState } from "react";
import { BookOpen, FileText, Flame, ShieldCheck } from "lucide-react";
import { ChangeImpactReport, GeneratedRunbookResponse, PostMortemResponse } from "../api/client";

interface PostMortemViewerProps {
  runbook: GeneratedRunbookResponse | null;
  changeImpact: ChangeImpactReport | null;
  postmortem: PostMortemResponse | null;
}

export const PostMortemViewer: React.FC<PostMortemViewerProps> = ({
  runbook,
  changeImpact,
  postmortem,
}) => {
  const [tab, setTab] = useState<"runbook" | "impact" | "postmortem">("runbook");

  return (
    <div className="bg-[#0d1224] border border-slate-800 rounded-xl overflow-hidden">
      {/* Tab Header */}
      <div className="flex flex-wrap border-b border-slate-800 bg-slate-950/60 px-4 pt-3 gap-2">
        <button
          onClick={() => setTab("runbook")}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition ${
            tab === "runbook"
              ? "border-cyan-400 text-cyan-300 bg-slate-900/70"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <BookOpen className="w-3.5 h-3.5" />
          5-Phase Intelligent Runbook
        </button>

        <button
          onClick={() => setTab("impact")}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition ${
            tab === "impact"
              ? "border-amber-400 text-amber-300 bg-slate-900/70"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Flame className="w-3.5 h-3.5" />
          Change Impact & Blast Radius
        </button>

        <button
          onClick={() => setTab("postmortem")}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition ${
            tab === "postmortem"
              ? "border-fuchsia-400 text-fuchsia-300 bg-slate-900/70"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <FileText className="w-3.5 h-3.5" />
          Blameless Post-Mortem (T-023)
        </button>
      </div>

      {/* Tab Body */}
      <div className="p-5">
        {tab === "runbook" && (
          <div className="space-y-4">
            {!runbook ? (
              <p className="text-xs text-slate-500">Loading intelligent runbook...</p>
            ) : (
              <>
                {runbook.provenance_warning && (
                  <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-500/40 text-xs text-amber-200">
                    {runbook.provenance_warning}
                  </div>
                )}

                {runbook.do_not_execute_warnings.length > 0 && (
                  <div className="p-3 rounded-lg bg-rose-950/30 border border-rose-500/40 text-xs text-rose-200 space-y-1">
                    <p className="font-mono font-bold text-rose-300">DO NOT EXECUTE WARNINGS:</p>
                    {runbook.do_not_execute_warnings.map((w, i) => (
                      <p key={i}>• {w}</p>
                    ))}
                  </div>
                )}

                <div className="space-y-2">
                  {runbook.steps.map((st) => (
                    <div
                      key={st.step_number}
                      className="bg-slate-950/75 border border-slate-800 rounded-lg p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/40 font-mono text-[10px]">
                            {st.phase}
                          </span>
                          <span className="text-xs font-semibold text-slate-100">
                            Step {st.step_number}: {st.title}
                          </span>
                        </div>
                        <p className="text-[11px] font-mono text-slate-400 mt-1">
                          Tool: <span className="text-fuchsia-300">{st.command_or_tool}</span> · Expected:{" "}
                          {st.expected_outcome}
                        </p>
                      </div>
                      <div className="shrink-0 flex items-center gap-2 text-[11px] font-mono">
                        <span className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-slate-300">
                          L{st.risk_level}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded border ${
                            st.requires_approval
                              ? "bg-amber-950/60 text-amber-300 border-amber-600/50"
                              : "bg-emerald-950/60 text-emerald-300 border-emerald-600/50"
                          }`}
                        >
                          {st.requires_approval ? "Human Gate" : "Auto"}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        )}

        {tab === "impact" && (
          <div className="space-y-4">
            {!changeImpact ? (
              <p className="text-xs text-slate-500">Loading change impact analysis...</p>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3">
                    <p className="text-[11px] font-mono text-slate-400 uppercase">Blast Radius Score</p>
                    <p className="text-xl font-bold text-amber-300 mt-1">
                      {(changeImpact.blast_radius_score * 100).toFixed(0)}%
                    </p>
                  </div>
                  <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3">
                    <p className="text-[11px] font-mono text-slate-400 uppercase">SLA Breach Risk</p>
                    <p className="text-xl font-bold text-rose-400 mt-1">{changeImpact.sla_breach_risk}</p>
                  </div>
                  <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3">
                    <p className="text-[11px] font-mono text-slate-400 uppercase">Downstream Services</p>
                    <p className="text-xs font-mono text-cyan-300 mt-1.5">
                      {changeImpact.downstream_blast_radius.join(", ") || "Isolated"}
                    </p>
                  </div>
                </div>

                <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3.5 space-y-1.5">
                  <p className="text-xs font-semibold text-slate-200">Detected Changes</p>
                  {changeImpact.detected_changes.map((chg, idx) => (
                    <p key={idx} className="text-xs font-mono text-amber-300">
                      • {chg}
                    </p>
                  ))}
                </div>

                <div className="bg-slate-950/70 border border-slate-800 rounded-lg p-3.5 space-y-1.5">
                  <p className="text-xs font-semibold text-emerald-300 flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4" />
                    Mandatory Safeguards
                  </p>
                  {changeImpact.recommended_safeguards.map((sg, idx) => (
                    <p key={idx} className="text-xs text-slate-300">
                      • {sg}
                    </p>
                  ))}
                </div>
              </>
            )}
          </div>
        )}

        {tab === "postmortem" && (
          <div className="space-y-4">
            {!postmortem ? (
              <p className="text-xs text-slate-500">Loading automated blameless post-mortem...</p>
            ) : (
              <>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 space-y-1">
                    <p className="text-[11px] font-mono text-slate-400 uppercase">Root Cause Summary</p>
                    <p className="text-slate-200">{postmortem.root_cause_summary}</p>
                  </div>
                  <div className="bg-slate-950/80 border border-slate-800 rounded-lg p-3 space-y-1">
                    <p className="text-[11px] font-mono text-slate-400 uppercase">
                      Resolution & Verification ({postmortem.verification_status})
                    </p>
                    <p className="text-emerald-300">{postmortem.resolution_summary}</p>
                  </div>
                </div>

                {postmortem.failed_or_rolled_back_actions.length > 0 && (
                  <div className="bg-rose-950/25 border border-rose-500/40 rounded-lg p-3 text-xs text-rose-200 space-y-1">
                    <p className="font-mono font-semibold text-rose-300">Failed / Rolled-Back Actions:</p>
                    {postmortem.failed_or_rolled_back_actions.map((act, idx) => (
                      <p key={idx}>• {act}</p>
                    ))}
                  </div>
                )}

                <div className="bg-slate-950 border border-slate-800 rounded-lg p-4">
                  <p className="text-[11px] font-mono text-fuchsia-300 uppercase mb-2">
                    Audit-Backed Markdown Artifact
                  </p>
                  <pre className="text-xs font-mono text-slate-300 whitespace-pre-wrap leading-relaxed max-h-80 overflow-y-auto">
                    {postmortem.markdown_content}
                  </pre>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
