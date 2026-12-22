"use client";

import { useEffect, useState } from "react";
import { SlidersHorizontal, List } from "lucide-react";
import {
  listExecutions,
  compareExecutions,
  type ExecutionSummary,
  type CompareResponse,
} from "@/lib/api";

export default function ComparisonsPage() {
  const [executions, setExecutions] = useState<ExecutionSummary[]>([]);
  const [baseline, setBaseline] = useState<string>("");
  const [candidate, setCandidate] = useState<string>("");
  const [comparing, setComparing] = useState(false);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listExecutions({ limit: 200 }).then((d) => setExecutions(d.executions));
  }, []);

  async function handleCompare() {
    setError(null);
    setResult(null);
    setComparing(true);
    try {
      const res = await compareExecutions(baseline, candidate);
      setResult(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setComparing(false);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Comparisons</h1>
        <p className="text-slate-400 text-sm">
          Compare two agent versions (baseline vs candidate) using real
          collected execution metrics. Nothing is fabricated.
        </p>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">
              Baseline
            </label>
            <select
              value={baseline}
              onChange={(e) => setBaseline(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">— baseline —</option>
              {executions.map((e) => (
                <option key={e.execution_id} value={e.execution_id}>
                  {e.execution_id} · {e.status}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">
              Candidate
            </label>
            <select
              value={candidate}
              onChange={(e) => setCandidate(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">— candidate —</option>
              {executions.map((e) => (
                <option key={e.execution_id} value={e.execution_id}>
                  {e.execution_id} · {e.status}
                </option>
              ))}
            </select>
          </div>
          <div className="flex h-[36px]">
            <button
              onClick={handleCompare}
              disabled={!baseline || !candidate || comparing}
              className="rounded bg-blue-600/10 border border-blue-500/30 px-4 py-2 text-sm text-blue-400 hover:bg-blue-600/20 disabled:opacity-50"
            >
              {comparing ? "Comparing…" : "Compare versions"}
            </button>
          </div>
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
            <SlidersHorizontal size={14} strokeWidth={2} className="text-blue-400" />
            Comparison result
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-sm mb-4">
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Baseline</div>
              <div className="text-slate-100 truncate">{result.baseline_execution_id}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Candidate</div>
              <div className="text-slate-100 truncate">{result.candidate_execution_id}</div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Regression</div>
              <div className={`text-xs font-bold ${result.regression_detected ? "text-red-400" : "text-green-400"}`}>
                {result.regression_detected ? "Detected" : "None"}
              </div>
            </div>
            <div className="bg-slate-800/50 rounded p-3">
              <div className="text-xs text-slate-400">Status delta</div>
              <div className="text-slate-100">
                {result.baseline_status} → {result.candidate_status}
              </div>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-[11px] text-left">
              <thead>
                <tr className="border-b border-slate-800">
                  <th className="px-4 py-3 text-slate-400 font-medium">Metric</th>
                  <th className="px-4 py-3 text-slate-400 font-medium text-right">Baseline</th>
                  <th className="px-4 py-3 text-slate-400 font-medium text-right">Candidate</th>
                  <th className="px-4 py-3 text-slate-400 font-medium text-right">Delta</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                <tr>
                  <td className="px-4 py-3 text-slate-300">Status</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.baseline_status}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.candidate_status}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.regression_detected ? "Regression" : "—"}
                  </td>
                </tr>
                <tr>
                  <td className="px-4 py-3 text-slate-300">Duration (ms)</td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.baseline_duration_ms != null ? result.baseline_duration_ms.toFixed(0) : "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.candidate_duration_ms != null ? result.candidate_duration_ms.toFixed(0) : "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.duration_delta_ms != null ? result.duration_delta_ms.toFixed(0) : "—"}
                  </td>
                </tr>
                <tr>
                  <td className="px-4 py-3 text-slate-300">Tool calls</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.baseline_tool_calls}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.candidate_tool_calls}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.tool_call_delta}</td>
                </tr>
                <tr>
                  <td className="px-4 py-3 text-slate-300">Errors</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.baseline_error_count}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.candidate_error_count}</td>
                  <td className="px-4 py-3 text-slate-400 text-right">{result.error_delta}</td>
                </tr>
                <tr>
                  <td className="px-4 py-3 text-slate-300">Tokens</td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.baseline_tokens != null ? result.baseline_tokens : "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.candidate_tokens != null ? result.candidate_tokens : "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-400 text-right">
                    {result.token_delta != null ? result.token_delta : "—"}
                  </td>
                </tr>
                <tr>
                  <td className="px-4 py-3 text-slate-300">Tool sequence changed</td>
                  <td className="px-4 py-3 text-slate-400 text-right" colSpan={3}>
                    {result.tool_sequence_changed ? "Yes" : "No"}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="bg-slate-800/50 rounded border border-slate-800 p-4">
              <div className="text-xs text-slate-400 mb-1 uppercase">Baseline tool sequence</div>
              <div className="text-[10px] text-slate-300 font-mono break-all">
                {result.baseline_tool_sequence.join(" → ") || "—"}
              </div>
            </div>
            <div className="bg-slate-800/50 rounded border border-slate-800 p-4">
              <div className="text-xs text-slate-400 mb-1 uppercase">Candidate tool sequence</div>
              <div className="text-[10px] text-slate-300 font-mono break-all">
                {result.candidate_tool_sequence.join(" → ") || "—"}
              </div>
            </div>
          </div>
        </div>
      )}

      {executions.length === 0 && (
        <p className="text-slate-400 text-sm text-center py-8">
          <List size={24} strokeWidth={2} className="mx-auto text-slate-600 mb-2" />
          No executions available to compare.
        </p>
      )}
    </div>
  );
}
