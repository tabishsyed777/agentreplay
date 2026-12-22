"use client";

import { useEffect, useState, FormEvent } from "react";
import { List, Play, Plus, Trash2 } from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

type TestCase = {
  id: string;
  name: string;
  input: string;
  expected_tools: string[];
  expected_outcome: string | null;
  expected_output: unknown;
  expect_error: boolean;
  error_type: string | null;
};

type EvalResult = {
  test_case: TestCase;
  execution_id: string;
  passed: boolean;
  checks: Record<string, boolean>;
  messages: string[];
  execution_status: string;
  tool_sequence: string[];
  error: unknown;
};

async function fetchJson(path: string, opts: RequestInit = {}): Promise<unknown> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...opts.headers },
    ...opts,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${res.status} ${res.statusText} ${text}`);
  }
  return res.json();
}

export default function EvaluationsPage() {
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [input, setInput] = useState("");
  const [expectedTools, setExpectedTools] = useState("");
  const [expectedOutcome, setExpectedOutcome] = useState("");

  // Evaluation runner state
  const [evalLoading, setEvalLoading] = useState(false);
  const [evalResult, setEvalResult] = useState<EvalResult | null>(null);
  const [evalError, setEvalError] = useState<string | null>(null);
  const [selectedCaseId, setSelectedCaseId] = useState("");
  const [selectedExecutionId, setSelectedExecutionId] = useState("");

  async function handleCreateTestCase(e: FormEvent) {
    e.preventDefault();
    setCreating(true);
    try {
      const created = (await fetchJson("/api/v1/test-cases", {
        method: "POST",
        body: JSON.stringify({
          name,
          input,
          expected_tools: expectedTools
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          expected_outcome: expectedOutcome || null,
        }),
      })) as TestCase;
      setTestCases((prev) => [created, ...prev]);
      setName("");
      setInput("");
      setExpectedTools("");
      setExpectedOutcome("");
    } catch (err) {
      alert("Failed to create test case: " + (err as Error).message);
    } finally {
      setCreating(false);
    }
  }

  async function handleDeleteTestCase(id: string) {
    if (!window.confirm("Delete this test case?")) return;
    try {
      await fetchJson(`/api/v1/test-cases/${encodeURIComponent(id)}`, {
        method: "DELETE",
      });
      setTestCases((prev) => prev.filter((tc) => tc.id !== id));
    } catch (err) {
      alert("Failed to delete test case: " + (err as Error).message);
    }
  }

  async function handleRunEvaluation(e: FormEvent) {
    e.preventDefault();
    setEvalLoading(true);
    setEvalResult(null);
    setEvalError(null);
    try {
      const testCase = testCases.find((tc) => tc.id === selectedCaseId);
      if (!testCase) throw new Error("test case not found");
      const res = (await fetchJson("/api/v1/evaluate", {
        method: "POST",
        body: JSON.stringify({
          test_case: testCase,
          execution_id: selectedExecutionId,
        }),
      })) as EvalResult;
      setEvalResult(res);
    } catch (err) {
      setEvalError((err as Error).message);
    } finally {
      setEvalLoading(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const data = (await fetchJson("/api/v1/test-cases")) as {
          test_cases: TestCase[];
        };
        if (!cancelled) setTestCases(data.test_cases ?? []);
      } catch (err) {
        console.error(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Evaluations</h1>
        <p className="text-slate-400 text-sm">
          Convert recorded executions into reusable regression test cases and
          evaluate agent versions against them.
        </p>
      </div>

      {/* Create test case */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-3 flex items-center gap-2">
          <Plus size={14} strokeWidth={2} className="text-blue-400" />
          Create a regression test case
        </h2>
        <form
          onSubmit={handleCreateTestCase}
          className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end"
        >
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. track-order"
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">Input (task)</label>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="e.g. Track my order"
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">
              Expected tools (comma separated)
            </label>
            <input
              value={expectedTools}
              onChange={(e) => setExpectedTools(e.target.value)}
              placeholder="e.g. order_lookup, notify_customer"
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">
              Expected outcome (substring)
            </label>
            <input
              value={expectedOutcome}
              onChange={(e) => setExpectedOutcome(e.target.value)}
              placeholder="e.g. Order status retrieved"
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <button
            disabled={creating}
            className="rounded bg-blue-600/10 border border-blue-500/30 px-4 py-2 text-sm text-blue-400 hover:bg-blue-600/20 disabled:opacity-50"
          >
            {creating ? "Creating…" : "Create test case"}
          </button>
        </form>
      </div>

      {/* Test case list */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-3 flex items-center gap-2">
          <List size={14} strokeWidth={2} className="text-slate-400" />
          Saved test cases ({testCases.length})
        </h2>
        {loading ? (
          <p className="text-slate-400 text-sm">Loading…</p>
        ) : testCases.length === 0 ? (
          <p className="text-slate-400 text-sm">
            No test cases yet. Create one above, or derive one from a failed
            execution.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left divide-y divide-slate-800/50">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-900/50">
                  <th className="px-4 py-3 text-slate-400 font-medium">Name</th>
                  <th className="px-4 py-3 text-slate-400 font-medium">Input</th>
                  <th className="px-4 py-3 text-slate-400 font-medium">Expected tools</th>
                  <th className="px-4 py-3 text-slate-400 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {testCases.map((tc) => (
                  <tr key={tc.id} className="hover:bg-slate-800/30 transition">
                    <td className="px-4 py-3 text-slate-200 truncate max-w-xs">
                      {tc.name}
                    </td>
                    <td className="px-4 py-3 text-slate-300 truncate max-w-xs">
                      {tc.input}
                    </td>
                    <td className="px-4 py-3 text-slate-400 text-xs truncate max-w-xs">
                      {tc.expected_tools.join(", ") || "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleDeleteTestCase(tc.id)}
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

      {/* Run evaluation */}
      <div className="rounded-lg border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-100 mb-3 flex items-center gap-2">
          <Play size={14} strokeWidth={2} className="text-blue-400" />
          Run evaluation against a recorded execution
        </h2>
        <p className="text-xs text-slate-500 mb-4">
          Evaluates a saved test case against a recorded execution using real
          collected metrics.
        </p>
        <form
          onSubmit={handleRunEvaluation}
          className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end"
        >
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">Test case</label>
            <select
              value={selectedCaseId}
              onChange={(e) => setSelectedCaseId(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            >
              <option value="">— select a test case —</option>
              {testCases.map((tc) => (
                <option key={tc.id} value={tc.id}>
                  {tc.name}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-xs text-slate-400 uppercase">Execution ID</label>
            <input
              value={selectedExecutionId}
              onChange={(e) => setSelectedExecutionId(e.target.value)}
              placeholder="e.g. exec-abc123"
              className="bg-slate-900 border border-slate-700 rounded px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <button
            disabled={evalLoading || !selectedCaseId || !selectedExecutionId}
            className="rounded bg-blue-600/10 border border-blue-500/30 px-4 py-2 text-sm text-blue-400 hover:bg-blue-600/20 disabled:opacity-50"
          >
            {evalLoading ? "Evaluating…" : "Run evaluation"}
          </button>
        </form>

        {evalError && (
          <div className="mt-4 rounded bg-red-500/10 border border-red-500/20 p-4">
            <span className="text-xs text-red-300">{evalError}</span>
          </div>
        )}

        {evalResult && (
          <div className="mt-4 rounded-lg border border-slate-800 bg-slate-900 p-4">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-100">
                Evaluation result
              </h3>
              <span
                className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium border ${evalResult.passed ? "bg-green-500/10 text-green-400 border-green-500/20" : "bg-red-500/10 text-red-400 border-red-500/20"}`}
              >
                {evalResult.passed ? "PASSED" : "FAILED"}
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-sm mb-4">
              <div className="bg-slate-800/50 rounded p-3">
                <div className="text-xs text-slate-400">Test case</div>
                <div className="text-slate-100 truncate">
                  {evalResult.test_case.name}
                </div>
              </div>
              <div className="bg-slate-800/50 rounded p-3">
                <div className="text-xs text-slate-400">Execution</div>
                <div className="text-slate-100 truncate">
                  {evalResult.execution_id}
                </div>
              </div>
              <div className="bg-slate-800/50 rounded p-3">
                <div className="text-xs text-slate-400">Execution status</div>
                <div className="text-slate-100">{evalResult.execution_status}</div>
              </div>
              <div className="bg-slate-800/50 rounded p-3">
                <div className="text-xs text-slate-400">Checks passed</div>
                <div className="text-slate-100">
                  {Object.values(evalResult.checks).filter(Boolean).length}/{Object.keys(evalResult.checks).length}
                </div>
              </div>
            </div>
            <div className="bg-slate-950 rounded border border-slate-800 p-3 overflow-x-auto">
              <table className="w-full text-[11px] text-left divide-y divide-slate-800/50">
                <thead>
                  <tr className="border-b border-slate-800">
                    <th className="px-3 py-2 text-slate-400 font-medium">Check</th>
                    <th className="px-3 py-2 text-slate-400 font-medium text-right">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(evalResult.checks).map(([check, ok]) => (
                    <tr key={check}>
                      <td className="px-3 py-2 text-slate-300">{check}</td>
                      <td className="px-3 py-2 text-right">
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border ${ok ? "bg-green-500/10 text-green-400 border-green-500/20" : "bg-red-500/10 text-red-400 border-red-500/20"}`}
                        >
                          {ok ? "pass" : "fail"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {evalResult.messages.length > 0 && (
              <div className="mt-3">
                <p className="text-xs text-slate-400 mb-1">Messages</p>
                <ul className="text-xs text-slate-300 list-disc pl-4 space-y-1">
                  {evalResult.messages.map((m, i) => (
                    <li key={i}>{m}</li>
                  ))}
                </ul>
              </div>
            )}
            {evalResult.error != null && (
              <div className="mt-3 rounded bg-red-500/10 border border-red-500/20 p-3">
                <p className="text-xs text-slate-400 mb-1">Execution error</p>
                <pre className="text-[10px] text-red-300 font-mono overflow-x-auto">
                  {JSON.stringify(evalResult.error, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
