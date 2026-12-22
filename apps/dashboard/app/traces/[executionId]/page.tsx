"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";

import {
  ChevronRight,
  ChevronDown,
  Play,
  AlertCircle,
  Copy,
  Search,
  X,
} from "lucide-react";
import {
  getExecution,
  replayExecution,
  type Event,
  type ExecutionDetail,
  type ReplayResponse,
  type ErrorInfo,
} from "@/lib/api";
import { formatTime } from "@/lib/utils";

export const dynamic = "force-dynamic";

function typeColor(type: string): string {
  if (type.includes("failed") || type.includes("error"))
    return "text-red-400";
  if (type.includes("completed")) return "text-green-400";
  if (type.includes("llm") || type.includes("tool")) return "text-blue-400";
  return "text-slate-400";
}

function statusColor(status: string): string {
  switch (status) {
    case "completed":
      return "bg-green-500/10 text-green-400 border-green-500/20";
    case "failed":
      return "bg-red-500/10 text-red-400 border-red-500/20";
    case "running":
      return "bg-yellow-500/10 text-yellow-400 border-yellow-500/20";
    default:
      return "bg-slate-500/10 text-slate-400 border-slate-500/20";
  }
}

function prettyJson(value: unknown): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function errorSummary(error: ErrorInfo | null): {
  type: string | null;
  message: string | null;
  traceback: string | null;
} | null {
  if (!error) return null;
  return {
    type: error.type ?? null,
    message: error.message ?? null,
    traceback: error.traceback ?? null,
  };
}

export default function TracePage() {
  const params = useParams();
  const executionId = params.executionId as string;
  const [execution, setExecution] = useState<ExecutionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [replaying, setReplaying] = useState(false);
  const [replayResult, setReplayResult] = useState<ReplayResponse | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [search, setSearch] = useState("");

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = await getExecution(executionId);
        if (!cancelled) setExecution(data);
      } catch (err) {
        console.error(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [executionId]);

  async function handleReplay() {
    setReplaying(true);
    try {
      const res = await replayExecution(executionId);
      setReplayResult(res);
    } catch (err) {
      console.error(err);
      alert("Replay failed: " + (err as Error).message);
    } finally {
      setReplaying(false);
    }
  }

  const events = execution?.events ?? [];
  const filtered = events.filter((e: Event) => {
    if (!search) return true;
    const s = search.toLowerCase();
    return (
      e.event_type.toLowerCase().includes(s) ||
      (e.tool_name && e.tool_name.toLowerCase().includes(s)) ||
      JSON.stringify(e.input ?? {}).toLowerCase().includes(s) ||
      JSON.stringify(e.output ?? {}).toLowerCase().includes(s)
    );
  });

  const toggle = useCallback((id: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  if (loading) return <div className="text-slate-400">Loading trace…</div>;
  if (!execution) return <div className="text-red-400">Trace not found.</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Trace</h1>
          <p className="text-slate-400 text-sm">{execution.execution_id}</p>
        </div>
        <div className="flex gap-2">
          <span
            className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium border ${statusColor(execution.status)}`}
          >
            {execution.status}
          </span>
          <button
            onClick={handleReplay}
            disabled={replaying}
            className="flex items-center gap-2 rounded bg-blue-600/10 border border-blue-500/30 px-3 py-2 text-xs text-blue-400 hover:bg-blue-600/20 disabled:opacity-50"
          >
            {replaying ? "Replaying…" : (
              <>
                <Play size={14} strokeWidth={2} /> Replay deterministically
              </>
            )}
          </button>
        </div>
      </div>

      {replayResult && (
        <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h2 className="text-sm font-semibold text-slate-100 mb-2 flex items-center gap-2">
            <Play size={14} strokeWidth={2} className="text-blue-400" />
            Replay result (deterministic — no external operations executed)
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-sm">
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Steps</div>
              <div className="text-slate-100">{replayResult.steps?.length}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Tool calls</div>
              <div className="text-slate-100">{replayResult.tool_call_count}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Errors</div>
              <div className="text-slate-100">{replayResult.error_count}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Duration</div>
              <div className="text-slate-100">
                {replayResult.total_duration_ms != null
                  ? `${replayResult.total_duration_ms.toFixed(0)} ms`
                  : "—"}
              </div>
            </div>
          </div>
          <div className="mt-3 text-xs text-slate-400">
            {replayResult.external_operations_executed
              ? "Warning: external operations were executed."
              : "No external operations were executed during replay."}
          </div>
        </div>
      )}

      <div className="flex items-center gap-2">
        <Search className="h-4 w-4 text-slate-500" />
        <input
          type="text"
          placeholder="Filter events by type, tool or content…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-8 pr-3 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        {search && (
          <button
            onClick={() => setSearch("")}
            className="ml-2 p-1 text-slate-500 hover:text-slate-200"
          >
            <X size={14} strokeWidth={2} />
          </button>
        )}
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 overflow-hidden">
        <table className="w-full text-[12px] text-left">
          <thead>
            <tr className="border-b border-slate-800 bg-slate-900/50 sticky top-0 z-10">
              <th className="px-4 py-3 text-slate-400 font-medium w-16">Time</th>
              <th className="px-4 py-3 text-slate-400 font-medium w-20">Type</th>
              <th className="px-4 py-3 text-slate-400 font-medium w-24">
                Tool / Model
              </th>
              <th className="px-4 py-3 text-slate-400 font-medium">Duration</th>
              <th className="px-4 py-3 text-slate-400 font-medium text-right">
                Span
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {filtered.map((event: Event) => {
              const isOpen = expanded.has(event.event_id);
              const err = errorSummary(event.error);
              return (
                <>
                  <tr
                    key={event.event_id}
                    className="group hover:bg-slate-800/30 transition"
                  >
                    <td className="px-4 py-3 text-slate-400 text-xs">
                      {formatTime(event.timestamp)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <span
                          className={`w-2 h-2 rounded-full ${typeColor(event.event_type)}`}
                        />
                        <span className={`text-xs font-medium capitalize ${typeColor(event.event_type)}`}>
                          {event.event_type.replace(/_/g, " ")}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-300 text-xs truncate max-w-xs">
                      {event.tool_name ?? event.model_id ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-slate-400 text-xs">
                      {event.duration_ms != null
                        ? `${event.duration_ms.toFixed(0)}ms`
                        : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => toggle(event.event_id)}
                        className="p-1 text-slate-600 group-hover:text-slate-300"
                      >
                        {isOpen ? (
                          <ChevronDown size={14} strokeWidth={2} />
                        ) : (
                          <ChevronRight size={14} strokeWidth={2} />
                        )}
                      </button>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr key={`${event.event_id}-detail`}>
                      <td colSpan={5} className="px-4 py-3 bg-slate-900/50">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          <EventPanel
                            label="Input"
                            value={event.input}
                            color="text-blue-400"
                          />
                          <EventPanel
                            label="Output"
                            value={event.output}
                            color="text-green-400"
                          />
                        </div>
                        {err && (
                          <div className="mt-3 rounded bg-red-500/10 border border-red-500/20 p-3">
                            <div className="flex items-center gap-2 mb-1">
                              <AlertCircle size={14} strokeWidth={2} className="text-red-400" />
                              <span className="text-xs font-bold text-red-400">Error</span>
                            </div>
                            <div className="text-[11px] text-red-300 font-mono">
                              {err.type}: {err.message}
                            </div>
                            {err.traceback && (
                              <pre className="mt-1 text-[10px] text-red-200 overflow-x-auto">
                                {err.traceback}
                              </pre>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  )}
                </>
              );
            })}
          </tbody>
        </table>
      </div>

      {filtered.length === 0 && events.length > 0 && (
        <p className="text-slate-400 text-sm text-center py-4">
          No events match your filter.
        </p>
      )}
    </div>
  );
}

function EventPanel({
  label,
  value,
  color,
}: {
  label: string;
  value: unknown;
  color: string;
}) {
  if (value == null) return null;
  const text = prettyJson(value);
  if (!text) return null;
  return (
    <div className="bg-slate-950 rounded border border-slate-800 p-3">
      <div className="flex items-center justify-between mb-2">
        <span className={`text-xs font-semibold uppercase tracking-wider ${color}`}>
          {label}
        </span>
        <button className="p-1 text-slate-500 hover:text-white" title="Copy">
          <Copy size={14} strokeWidth={2} />
        </button>
      </div>
      <pre className="text-[10px] text-slate-300 font-mono overflow-x-auto break-all">
        {text}
      </pre>
    </div>
  );
}
