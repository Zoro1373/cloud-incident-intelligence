import React, { useState } from "react";
import { AlertTriangle, Brain, CheckCircle2, Database, Sparkles } from "lucide-react";
import { apiClient, Incident, RecallResponse, UserRole } from "../api/client";

interface MemoryProvenanceProps {
  incident: Incident;
  memory: RecallResponse | null;
  hindsightReflection: string | null;
  antiPatterns: string[];
  role: UserRole;
  onResolutionConfirmed: (updated: Incident) => void;
}

export const MemoryProvenance: React.FC<MemoryProvenanceProps> = ({
  incident,
  memory,
  hindsightReflection,
  antiPatterns,
  role,
  onResolutionConfirmed,
}) => {
  const [notes, setNotes] = useState("Root cause and recovery verified; promote to iir-verified bank.");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const knowledgeClass = incident.knowledge_class || "UNKNOWN";
  const kcBadgeClass =
    knowledgeClass === "KNOWN"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
      : knowledgeClass === "RELATED"
      ? "bg-amber-500/20 text-amber-300 border-amber-500/50"
      : "bg-fuchsia-500/20 text-fuchsia-300 border-fuchsia-500/50";

  const handleConfirmResolution = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await apiClient.confirmIncidentResolution(incident.id, notes, "CONFIRMED");
      setSuccessMsg(`Resolution confirmed and retained into Hindsight 'iir-verified' bank!`);
      onResolutionConfirmed(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm resolution");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* 1. Knowledge Classification & Hindsight Reflect Synthesis */}
      <div className="bg-[#0d1224] border border-cyan-500/25 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Brain className="w-4 h-4 text-fuchsia-400" />
            <h3 className="text-sm font-semibold text-slate-100">Hindsight Persistent Memory & Provenance</h3>
          </div>
          <div className="flex items-center gap-2">
            <span className={`px-2.5 py-0.5 rounded-full text-xs font-mono font-bold border ${kcBadgeClass}`}>
              {knowledgeClass}
            </span>
            {memory && (
              <span className="text-xs font-mono text-slate-400">
                {memory.verified_count} Verified · {memory.unverified_count} Unverified
              </span>
            )}
          </div>
        </div>

        {/* Hindsight Reflect Advisory Synthesis */}
        {hindsightReflection && (
          <div className="bg-fuchsia-950/25 border border-fuchsia-500/30 rounded-lg p-3.5 space-y-1">
            <p className="text-[11px] font-mono uppercase tracking-wider text-fuchsia-300 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              Hindsight Reflect Synthesis (Advisory Hypothesis)
            </p>
            <p className="text-xs text-slate-200 leading-relaxed">{hindsightReflection}</p>
          </div>
        )}

        {/* DO NOT EXECUTE Anti-Pattern Warnings */}
        {antiPatterns.length > 0 && (
          <div className="bg-rose-950/30 border border-rose-500/40 rounded-lg p-3.5 space-y-1.5">
            <p className="text-[11px] font-mono uppercase tracking-wider text-rose-300 flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5" />
              Known Anti-Patterns & Failed Attempts (DO NOT EXECUTE)
            </p>
            <ul className="space-y-1">
              {antiPatterns.map((pat, idx) => (
                <li key={idx} className="text-xs text-rose-200 flex items-start gap-2">
                  <span className="text-rose-400 font-bold">×</span>
                  <span>{pat}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Recalled Memories List */}
        <div className="space-y-2.5">
          <p className="text-xs font-medium text-slate-400 flex items-center gap-1.5">
            <Database className="w-3.5 h-3.5 text-cyan-400" />
            Recalled Cross-Bank Excerpts
          </p>
          {!memory || memory.items.length === 0 ? (
            <div className="p-4 border border-dashed border-slate-800 rounded-lg text-xs text-slate-500 text-center">
              Zero matching historical memories recalled — treating as novel investigation.
            </div>
          ) : (
            memory.items.map((item) => {
              const isVerified = item.provenance === "VERIFIED";
              return (
                <div
                  key={item.memory_id}
                  className={`rounded-lg border p-3 space-y-1.5 ${
                    isVerified
                      ? "bg-emerald-950/20 border-emerald-500/35"
                      : "bg-amber-950/20 border-amber-500/35"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded font-bold border ${
                          isVerified
                            ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/50"
                            : "bg-amber-500/20 text-amber-300 border-amber-500/50"
                        }`}
                      >
                        {item.provenance} ({item.bank_id})
                      </span>
                      {item.incident_id && <span className="text-cyan-300">{item.incident_id}</span>}
                      {item.service && <span className="text-slate-400">{item.service}</span>}
                    </div>
                    <span className="text-slate-400">score: {item.score.toFixed(2)}</span>
                  </div>
                  <pre className="text-xs text-slate-200 whitespace-pre-wrap font-sans leading-relaxed">
                    {item.content}
                  </pre>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* 2. Human Confirmation & Verified Hindsight Bank Promotion */}
      <div className="bg-[#0d1224] border border-emerald-500/30 rounded-xl p-5">
        <div className="flex items-center justify-between mb-3">
          <h4 className="text-sm font-semibold text-emerald-200 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            Confirm Resolution & Promote to Verified Hindsight Bank
          </h4>
          {incident.human_confirmation && (
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
              RETAINED TO iir-verified
            </span>
          )}
        </div>

        {incident.human_confirmation ? (
          <div className="bg-emerald-950/30 border border-emerald-700/50 rounded-lg p-3 text-xs text-emerald-200 space-y-1">
            <p>
              <strong>Confirmed by:</strong> {incident.human_confirmation.user} at{" "}
              <span className="font-mono">{incident.human_confirmation.timestamp}</span>
            </p>
            <p>
              <strong>Notes:</strong> {incident.human_confirmation.notes}
            </p>
          </div>
        ) : (
          <form onSubmit={handleConfirmResolution} className="space-y-3">
            <p className="text-xs text-slate-400">
              RetainGate strictly blocks unverified incidents from <code className="text-cyan-300">iir-verified</code>.
              Confirm root cause & fix to close the incident and persist verified institutional memory.
            </p>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={2}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
              placeholder="Human verification sign-off notes..."
            />
            {error && <p className="text-xs text-rose-400 font-mono">{error}</p>}
            {successMsg && <p className="text-xs text-emerald-400 font-mono">{successMsg}</p>}
            <button
              type="submit"
              disabled={submitting || (role !== "engineer" && role !== "admin")}
              className="px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500 disabled:opacity-40 transition shadow-[0_0_15px_rgba(16,185,129,0.3)]"
            >
              {submitting ? "Promoting to iir-verified..." : "Confirm Resolution & Retain Verified Memory"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
