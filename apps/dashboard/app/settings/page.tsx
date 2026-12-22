"use client";

import type { ReactNode } from "react";
import { Shield, Bell, Trash2 } from "lucide-react";

export default function SettingsPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Settings</h1>
        <p className="text-slate-400 text-sm">
          Configure storage, retention, redaction and privacy options for
          AgentReplay.
        </p>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-4">Storage</h2>
        <div className="space-y-4">
          <div className="flex items-center justify-between p-3 rounded bg-slate-800/30 border border-slate-800/50">
            <div>
              <div className="text-sm text-slate-200 font-medium">Local storage directory</div>
              <div className="text-xs text-slate-400 mt-1">
                ~/.agentreplay/storage
              </div>
            </div>
            <div className="text-xs text-green-400">Local-first</div>
          </div>
          <div className="flex items-center justify-between p-3 rounded bg-slate-800/30 border border-slate-800/50">
            <div>
              <div className="text-sm text-slate-200 font-medium">Backend</div>
              <div className="text-xs text-slate-400 mt-1">SQLite (local)</div>
            </div>
            <div className="text-xs text-slate-400">PostgreSQL supported</div>
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-4">Privacy & redaction</h2>
        <div className="space-y-4">
          <SettingRow
            icon={<Shield size={16} strokeWidth={2} />}
            label="Redact API keys and credentials"
            description="Recorded execution data is scanned for secrets before storage. Never exposed in dashboard logs or reports."
            enabled
          />
          <SettingRow
            icon={<Bell size={16} strokeWidth={2} />}
            label="Avoid logging sensitive prompts by default"
            description="Prompts and outputs are not logged unless you explicitly opt in."
            enabled
          />
          <SettingRow
            icon={<Trash2 size={16} strokeWidth={2} />}
            label="Retention and deletion policies"
            description="Configurable retention periods and one-click deletion of recorded executions."
            enabled
          />
        </div>
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-4">Security notes</h2>
        <ul className="text-xs text-slate-400 space-y-2 list-disc pl-5">
          <li>AgentReplay is local-first by default; no data leaves your machine.</li>
          <li>Cloud storage requires explicit consent.</li>
          <li>No unnecessary telemetry is collected.</li>
          <li>Recorded tool calls are never re-executed during deterministic replay.</li>
        </ul>
      </div>
    </div>
  );
}

function SettingRow({ icon, label, description, enabled }: { icon: ReactNode; label: string; description: string; enabled: boolean }) {
  return (
    <div className="flex items-center justify-between p-3 rounded bg-slate-800/30 border border-slate-800/50">
      <div className="flex items-center gap-3">
        <div className={`w-5 h-5 rounded-full ${enabled ? "bg-green-500/20 text-green-400" : "bg-slate-600 text-slate-500"} flex items-center justify-center`}>
          {icon}
        </div>
        <div>
          <div className="text-sm text-slate-200 font-medium">{label}</div>
          <div className="text-xs text-slate-500 mt-1">{description}</div>
        </div>
      </div>
      <span
        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border ${enabled ? "bg-green-500/10 text-green-400 border-green-500/20" : "bg-slate-600/20 text-slate-500 border-slate-600/30"}`}
      >
        {enabled ? "On" : "Off"}
      </span>
    </div>
  );
}
