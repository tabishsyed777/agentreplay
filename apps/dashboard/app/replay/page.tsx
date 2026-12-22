"use client";

import { useEffect, useState } from "react";
import { Play, List, AlertTriangle } from "lucide-react";
import {
  listExecutions,
  replayExecution,
  type ExecutionSummary,
  type ReplayResponse,
} from "@/lib/api";

export default function ReplayPage() {
  const [executions, setExecutions] = useState<ExecutionSummary[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [replaying, setReplaying] = useState(false);
  const [result, setResult] = useState<ReplayResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listExecutions({ limit: 200 }).then((d) => setExecutions(d.executions));
  }, []);

  async function handleReplay() {
    setError(null);
    setResult(null);
    setReplaying(true);
    try {
      const res = await replayExecution(selected);
      setResult(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setReplaying(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Replay</h1>
        <p className="text-slate-400 text-sm">
          Replay a recorded execution deterministically. Recorded tool inputs
          and outputs are reused — no external operations are executed.
        </p>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <div className="flex flex-col md:flex-row gap-4 items-start md:items-end">
          <div className="flex-1 min-w-[260px]">
            <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">
              Select execution to replay
            </label>
            <select
              value={selected}
              onChange={(e) => setSelected(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">— Choose an execution —</option>
              {executions.map((e) => (
                <option key={e.execution_id} value={e.execution_id}>
                  {e.execution_id} · {e.agent_id} · {e.status}
                </option>
              ))}
            </select>
          </div>
          <button
            onClick={handleReplay}
            disabled={!selected || replaying}
            className="rounded bg-blue-600/10 border border-blue-500/30 px-4 py-2 text-sm text-blue-400 hover:bg-blue-600/20 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
          >
            {replaying ? (
              <>
                <Play size={14} strokeWidth={2} className="animate-spin" /> Replaying…
              </>
            ) : (
              <>
                <Play size={14} strokeWidth={2} /> Replay deterministically
              </>
            )}
          </button>
        </div>

        <div className="mt-5 rounded bg-red-500/10 border border-red-500/20 p-4">
          <AlertTriangle size={16} strokeWidth={2} className="text-red-400 mr-2" />
          <span className="text-xs text-red-300">
            Deterministic replay only replays recorded interactions. Destructive
            or financial actions are never re-executed without explicit
            authorization.
          </span>
        </div>
      </div>

      {error && (
        <div className="rounded bg-red-500/10 border border-red-500/20 p-4">
          <span className="text-xs text-red-300">{error}</span>
        </div>
      )}

      {result && (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
          <h2 className="text-sm font-semibold text-slate-100 mb-3 flex items-center gap-2">
            <Play size={14} strokeWidth={2} className="text-blue-400" />
            Replay result
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-sm mb-4">
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Execution</div>
              <div className="text-slate-100 truncate">{result.execution_id}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Mode</div>
              <div className="text-slate-100 capitalize">{result.mode}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Status</div>
              <div className="text-slate-100">{result.status}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Duration</div>
              <div className="text-slate-100">
                {result.total_duration_ms != null ? `${result.total_duration_ms.toFixed(0)} ms` : "—"}
              </div>
            </div>
          </div>
          <div className="bg-slate-950 rounded border border-slate-800 p-4 overflow-x-auto">
            <table className="w-full text-[11px] text-left">
              <thead>
                <tr className="border-b border-slate-800">
                  <th className="px-3 py-2 text-slate-400 font-medium">#</th>
                  <th className="px-3 py-2 text-slate-400 font-medium">Event type</th>
                  <th className="px-3 py-2 text-slate-400 font-medium">Tool</th>
                  <th className="px-3 py-2 text-slate-400 font-medium">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {(result?.steps ?? []).map((s, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 text-slate-500">{s.step}</td>
                    <td className="px-3 py-2 text-slate-300 capitalize truncate">
                      {s.event_type.replace(/_/g, " ")}
                    </td>
                    <td className="px-3 py-2 text-slate-400 text-xs truncate">
                      {s.tool_name ?? "—"}
                    </td>
                    <td className="px-3 py-2 text-slate-400 text-xs">
                      {s.duration_ms != null ? `${s.duration_ms.toFixed(0)}ms` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-3 text-xs text-slate-400">
            External operations executed:{result.external_operations_executed
              ? " yes"
              : " no"}
          </div>
        </div>
      )}

      {executions.length === 0 && (
        <p className="text-slate-400 text-sm text-center py-8">
          <List size={24} strokeWidth={2} className="mx-auto text-slate-600 mb-2" />
          No executions available to replay.
        </p>
      )}
    </div>
  );
}
