import React, { useState } from "react";
import { OctagonAlert, RotateCcw, ShieldAlert } from "lucide-react";
import { apiClient, UserRole } from "../api/client";

interface EmergencyStopProps {
  role: UserRole;
  globalHalted: boolean;
  onGlobalHaltedChange: (halted: boolean) => void;
  incidentId?: string;
  incidentState?: string;
  onIncidentStopped?: () => void;
  compact?: boolean;
}

export const EmergencyStop: React.FC<EmergencyStopProps> = ({
  role,
  globalHalted,
  onGlobalHaltedChange,
  incidentId,
  incidentState,
  onIncidentStopped,
  compact = false,
}) => {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [reason, setReason] = useState("Manual SRE emergency stop engaged");

  const handleGlobalStop = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      await apiClient.triggerGlobalStop(reason);
      onGlobalHaltedChange(true);
      setFeedback("GLOBAL KILLSWITCH ENGAGED — All autonomous execution halted.");
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Failed to engage global stop");
    } finally {
      setBusy(false);
    }
  };

  const handleGlobalReset = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      await apiClient.resetGlobalStop("SRE command center operator reset");
      onGlobalHaltedChange(false);
      setFeedback("Global emergency killswitch reset — System active.");
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Failed to reset global stop");
    } finally {
      setBusy(false);
    }
  };

  const handleIncidentStop = async () => {
    if (!incidentId) return;
    setBusy(true);
    setFeedback(null);
    try {
      await apiClient.stopIncident(incidentId, reason);
      setFeedback(`Incident ${incidentId} halted immediately.`);
      onIncidentStopped?.();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Failed to halt incident");
    } finally {
      setBusy(false);
    }
  };

  if (compact) {
    return (
      <div className="flex items-center space-x-2">
        {globalHalted ? (
          <button
            onClick={handleGlobalReset}
            disabled={busy || role !== "admin"}
            title={role !== "admin" ? "Switch role to admin to reset global stop" : "Reset Global Emergency Stop"}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/50 hover:bg-amber-500/25 disabled:opacity-40 transition"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Killswitch
          </button>
        ) : (
          <button
            onClick={handleGlobalStop}
            disabled={busy || role !== "admin"}
            title={role !== "admin" ? "Admin role required for Global Emergency Stop" : "Trigger Global Emergency Stop"}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-600/20 text-rose-300 border border-rose-500/60 hover:bg-rose-600/35 shadow-[0_0_15px_rgba(244,63,94,0.25)] disabled:opacity-40 transition"
          >
            <OctagonAlert className="w-3.5 h-3.5" />
            Global E-Stop
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      className={`rounded-xl border p-4 transition ${
        globalHalted || incidentState === "HALTED"
          ? "bg-rose-950/40 border-rose-500/70 shadow-[0_0_24px_rgba(244,63,94,0.2)]"
          : "bg-slate-900/80 border-rose-900/50"
      }`}
    >
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-lg bg-rose-500/15 border border-rose-500/40 text-rose-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-rose-200 flex items-center gap-2">
              Emergency Stop Killswitch Controls
              {globalHalted && (
                <span className="px-2 py-0.5 text-[10px] rounded bg-rose-600 text-white uppercase tracking-wider animate-pulse">
                  SYSTEM HALTED
                </span>
              )}
              {incidentState === "HALTED" && (
                <span className="px-2 py-0.5 text-[10px] rounded bg-amber-600 text-white uppercase tracking-wider">
                  INCIDENT HALTED
                </span>
              )}
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Immediately halts single-use ActionTicket issuance and isolated executor runs via Supervisor controls.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Emergency halt reason..."
            className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 w-56 focus:outline-none focus:border-rose-500"
          />

          {incidentId && incidentState !== "HALTED" && (
            <button
              onClick={handleIncidentStop}
              disabled={busy || role === "viewer"}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-600/20 text-amber-300 border border-amber-500/60 hover:bg-amber-600/35 disabled:opacity-40 transition"
            >
              <OctagonAlert className="w-3.5 h-3.5" />
              Stop Incident {incidentId}
            </button>
          )}

          {globalHalted ? (
            <button
              onClick={handleGlobalReset}
              disabled={busy || role !== "admin"}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600/20 text-emerald-300 border border-emerald-500/60 hover:bg-emerald-600/35 disabled:opacity-40 transition"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset Global Stop (Admin)
            </button>
          ) : (
            <button
              onClick={handleGlobalStop}
              disabled={busy || role !== "admin"}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-600 text-white hover:bg-rose-500 shadow-[0_0_16px_rgba(244,63,94,0.4)] disabled:opacity-40 transition"
            >
              <OctagonAlert className="w-3.5 h-3.5" />
              Global System Stop (Admin)
            </button>
          )}
        </div>
      </div>

      {feedback && (
        <p className="mt-2.5 text-xs font-mono text-rose-200 bg-rose-950/60 border border-rose-800/60 rounded px-3 py-1.5">
          {feedback}
        </p>
      )}
    </div>
  );
};
