"use client";

import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { List, Activity, AlertCircle, CheckCircle2 } from "lucide-react";
import {
  listExecutions,
  type ExecutionSummary,
} from "@/lib/api";
import { statusColor } from "@/lib/utils";

export default function OverviewPage() {
  const [executions, setExecutions] = useState<ExecutionSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listExecutions({ limit: 200 })
      .then((data) => setExecutions(data.executions))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const total = executions.length;
  const completed = executions.filter((e) => e.status === "completed").length;
  const failed = executions.filter((e) => e.status === "failed").length;
  const running = executions.filter((e) => e.status === "running").length;
  const successRate = total ? Math.round((completed / total) * 100) : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Overview</h1>
        <p className="text-slate-400 text-sm">
          Execution volume, success rate and recent activity across all
          projects.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          label="Total executions"
          value={total}
          icon={<List size={20} strokeWidth={2} />}
          color="text-slate-400"
        />
        <StatCard
          label="Success rate"
          value={`${successRate}%`}
          icon={<CheckCircle2 size={20} strokeWidth={2} />}
          color="text-green-400"
        />
        <StatCard
          label="Completed"
          value={completed}
          icon={<CheckCircle2 size={20} strokeWidth={2} />}
          color="text-green-400"
        />
        <StatCard
          label="Failed"
          value={failed}
          icon={<AlertCircle size={20} strokeWidth={2} />}
          color="text-red-400"
        />
        <StatCard
          label="Running"
          value={running}
          icon={<Activity size={20} strokeWidth={2} />}
          color="text-yellow-400"
        />
      </div>

      <div className="bg-slate-900/50 rounded-lg border border-slate-800 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-3">
          Recent executions
        </h2>
        {loading ? (
          <p className="text-slate-400 text-sm">Loading...</p>
        ) : executions.length === 0 ? (
          <p className="text-slate-400 text-sm">
            No executions recorded yet. Use the AgentReplay SDK to record your
            first agent execution.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-slate-800">
                  <th className="pb-2 text-slate-400 font-medium">ID</th>
                  <th className="pb-2 text-slate-400 font-medium">Agent</th>
                  <th className="pb-2 text-slate-400 font-medium">Status</th>
                  <th className="pb-2 text-slate-400 font-medium">Events</th>
                  <th className="pb-2 text-slate-400 font-medium">Started at</th>
                </tr>
              </thead>
              <tbody>
                {executions.slice(0, 10).map((e) => (
                  <tr key={e.execution_id} className="border-b border-slate-800/50">
                    <td className="py-2 text-slate-200 truncate max-w-xs">
                      {e.execution_id}
                    </td>
                    <td className="py-2 text-slate-300 truncate max-w-xs">
                      {e.agent_id}
                    </td>
                    <td className="py-2">
                      <span
                        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border ${statusColor(e.status)}`}
                      >
                        {e.status}
                      </span>
                    </td>
                    <td className="py-2 text-slate-300">{e.event_count}</td>
                    <td className="py-2 text-slate-400 text-xs">
                      {new Date(e.started_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  icon,
  color,
}: {
  label: string;
  value: ReactNode;
  icon: ReactNode;
  color: string;
}) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900 p-4">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <div
            className={`w-8 h-8 rounded bg-blue-500/20 text-blue-400 flex items-center justify-center ${color}`}
          >
            {icon}
          </div>
          <p className="text-xs text-slate-400">{label}</p>
        </div>
      </div>
      <div className="text-2xl font-bold text-slate-100">{value}</div>
    </div>
  );
}
