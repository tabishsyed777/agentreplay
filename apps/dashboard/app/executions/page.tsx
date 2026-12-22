"use client";

import { useEffect, useState } from "react";
import { Search, Trash2, Activity } from "lucide-react";
import {
  listExecutions,
  deleteExecution,
  type ExecutionSummary,
} from "@/lib/api";
import { statusColor } from "@/lib/utils";

export default function ExecutionsPage() {
  const [executions, setExecutions] = useState<ExecutionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = await listExecutions({
          status: filterStatus || undefined,
          limit: 200,
        });
        const filtered = search
          ? data.executions.filter(
              (e) =>
                e.execution_id.includes(search) ||
                e.agent_id.includes(search),
            )
          : data.executions;
        if (!cancelled) setExecutions(filtered);
      } catch (err) {
        console.error(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filterStatus, search]);

  async function handleDelete(id: string) {
    const confirmed = window.confirm("Delete this execution trace?");
    if (!confirmed) return;
    try {
      await deleteExecution(id);
      setExecutions((rows) => rows.filter((e) => e.execution_id !== id));
    } catch (err) {
      console.error(err);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Executions</h1>
        <p className="text-slate-400 text-sm">
          Search and filter historical agent executions.
        </p>
      </div>

      <div className="flex flex-col md:flex-row gap-3 items-start md:items-end">
        <div className="relative w-full md:w-72">
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-500" />
          <input
            type="text"
            placeholder="Search execution ID or agent…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded bg-slate-900 border border-slate-700 text-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="">All statuses</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="running">Running</option>
        </select>
      </div>

      {loading ? (
        <p className="text-slate-400 text-sm">Loading…</p>
      ) : executions.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center">
          <Activity size={32} strokeWidth={2} className="mx-auto text-slate-600 mb-2" />
          <p className="text-slate-400 text-sm">
            No executions match your filter.
          </p>
        </div>
      ) : (
        <div className="rounded-lg border border-slate-800 bg-slate-900 overflow-hidden">
          <table className="w-full text-sm text-left">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-900/50">
                <th className="px-4 py-3 text-slate-400 font-medium">Execution ID</th>
                <th className="px-4 py-3 text-slate-400 font-medium">Agent</th>
                <th className="px-4 py-3 text-slate-400 font-medium">Status</th>
                <th className="px-4 py-3 text-slate-400 font-medium">Events</th>
                <th className="px-4 py-3 text-slate-400 font-medium">Started at</th>
                <th className="px-4 py-3 text-slate-400 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {executions.map((e) => (
                <tr
                  key={e.execution_id}
                  className="hover:bg-slate-800/30 transition group"
                >
                  <td className="px-4 py-3 text-slate-200 truncate max-w-xs">
                    {e.execution_id}
                  </td>
                  <td className="px-4 py-3 text-slate-300 truncate max-w-xs">
                    {e.agent_id}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border ${statusColor(e.status)}`}
                    >
                      {e.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{e.event_count}</td>
                  <td className="px-4 py-3 text-slate-400 text-xs">
                    {new Date(e.started_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => handleDelete(e.execution_id)}
                      className="text-slate-500 hover:text-red-400 p-1"
                      title="Delete"
                    >
                      <Trash2 size={16} strokeWidth={2} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
