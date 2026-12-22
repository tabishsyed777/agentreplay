"use client";

import { useEffect, useState } from "react";
import { Folder } from "lucide-react";
import { listExecutions, type ExecutionSummary } from "@/lib/api";
import { statusColor } from "@/lib/utils";

export default function ProjectsPage() {
  const [executions, setExecutions] = useState<ExecutionSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listExecutions({ limit: 500 }).then((d) => {
      setExecutions(d.executions);
      setLoading(false);
    });
  }, []);

  const byProject = new Map<string, ExecutionSummary[]>();
  for (const e of executions) {
    const key = e.project_name ?? "default";
    if (!byProject.has(key)) byProject.set(key, []);
    byProject.get(key)!.push(e);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Projects</h1>
        <p className="text-slate-400 text-sm">
          Group executions by project. Grouping is derived from the
          ``project_name`` recorded by the SDK.
        </p>
      </div>

      {loading ? (
        <p className="text-slate-400 text-sm">Loading…</p>
      ) : byProject.size === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center">
          <Folder size={32} strokeWidth={2} className="mx-auto text-slate-600 mb-2" />
          <p className="text-slate-400 text-sm">No projects recorded yet.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {[...byProject.entries()].map(([project, items]) => {
            const completed = items.filter((e) => e.status === "completed").length;
            const failed = items.filter((e) => e.status === "failed").length;
            let rowStatus = "running";
            if (failed > 0) rowStatus = "failed";
            else if (completed === items.length) rowStatus = "completed";
            return (
              <div key={project} className="rounded-lg border border-slate-800 bg-slate-900 overflow-hidden">
                <div className="border-b border-slate-800 bg-slate-900/30 px-4 py-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <Folder size={16} strokeWidth={2} className="text-blue-400" />
                      <span className="text-sm font-medium text-slate-100">{project}</span>
                    </div>
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border ${statusColor(rowStatus)}`}
                    >
                      {items.length} executions
                    </span>
                  </div>
                </div>
                <div className="px-4 py-3">
                  <div className="flex gap-4 text-xs text-slate-400">
                    <span>Completed: {completed}</span>
                    <span className="text-red-400">Failed: {failed}</span>
                    <span className="text-yellow-400">Running: {items.filter((e) => e.status === "running").length}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
