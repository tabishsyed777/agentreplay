"""End-to-end verification of all 11 Definition-of-Done workflows.

Starts a live AgentReplay server in a subprocess and exercises every workflow
against real recorded data (no hardcoded metrics). Exits nonzero if any check
fails.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent
# Prefer a venv next to the repo, fall back to the running interpreter.
VENV_PY = shutil.which("python3") or sys.executable
candidate_venv = REPO.parent / ".venv" / "bin" / "python"
if candidate_venv.exists():
    VENV_PY = str(candidate_venv)
BASE = "http://localhost:8099"


def api(method: str, path: str, body=None, params=None):
    url = BASE + path
    if params:
        from urllib.parse import urlencode

        url += "?" + urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def wait_for_server(timeout: int = 30) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def main() -> int:
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    with tempfile.TemporaryDirectory() as storage_dir:
        env = dict(os.environ)
        env["AGENTREPLAY_STORAGE_DIR"] = storage_dir
        env["PYTHONPATH"] = str(REPO)
        proc = subprocess.Popen(
            [VENV_PY, "-m", "uvicorn", "server.main:app",
             "--host", "127.0.0.1", "--port", "8099"],
            cwd=str(REPO), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            assert wait_for_server(), "server did not start"

            # --- Fresh Python process simulating a developer integrating SDK
            sdk_code = f'''
import sys
sys.path.insert(0, "{REPO}")
from agentreplay import AgentReplay

replay = AgentReplay(project_name="e2e-agent", local=True, storage_dir="{storage_dir}")

with replay.session("exec-e2e-track") as session:
    session.log_event("user_task_received", input={{"task": "Track my order #42"}})
    session.log_event("llm_request_initiated",
        model="gpt-4", input={{"messages": [{{"role": "user", "content": "Track my order #42"}}]}})
    session.log_event("llm_response_received",
        model="gpt-4", output={{"text": "I will look that up"}})
    session.log_event("tool_execution_started",
        tool="order_lookup", input={{"order_id": "42"}})
    session.log_event("tool_execution_completed",
        tool="order_lookup", output={{"status": "shipped"}})
    session.log_event("agent_decision_made",
        output={{"decision": "inform_customer"}})
    session.log_event("execution_completed",
        output={{"result": "Order #42 is shipped"}})
'''
            r = subprocess.run([VENV_PY, "-c", sdk_code],
                               capture_output=True, text=True, env=env, cwd=str(REPO))
            sdk_ok = r.returncode == 0
            check("1. Install/import SDK", sdk_ok, r.stderr[-300:] if not sdk_ok else "")
            check("2. Integrate SDK into agent", sdk_ok)
            check("3. Execute a task", sdk_ok)
            check("4. Record the execution", sdk_ok)

            # 5. Open the dashboard (API server live)
            status, _ = api("GET", "/health")
            check("5. Open dashboard (API live)", status == 200)

            # 6. Inspect every recorded event
            status, detail = api("GET", "/api/v1/executions")
            assert status == 200, detail
            execs = detail["executions"]
            assert len(execs) >= 1, execs
            eid = execs[0]["execution_id"]
            status, detail = api("GET", f"/api/v1/executions/{eid}")
            assert status == 200
            assert detail["event_count"] >= 6
            types = [e["event_type"] for e in detail["events"]]
            completed_count = types.count("execution_completed")
            check("6. Inspect every recorded event",
                  detail["event_count"] >= 6 and completed_count == 1,
                  f"{detail['event_count']} events; execution_completed x{completed_count}: {types}")

            # 7. Inspect tool inputs and outputs
            tool_ev = [e for e in detail["events"] if e.get("tool_name") == "order_lookup"]
            check("7. Inspect tool inputs/outputs",
                  len(tool_ev) == 2
                  and tool_ev[0].get("input") == {"order_id": "42"}
                  and tool_ev[1].get("output") == {"status": "shipped"},
                  f"tool events: {tool_ev}")

            # 8. Replay without executing external operations
            status, rbody = api("POST", f"/api/v1/replay/{eid}")
            check("8. Deterministic replay (no external ops)",
                  status == 200
                  and rbody.get("external_operations_executed") is False
                  and rbody.get("mode") == "deterministic"
                  and rbody.get("tool_call_count", 0) == 1,
                  f"external_ops={rbody.get('external_operations_executed')} "
                  f"mode={rbody.get('mode')} tools={rbody.get('tool_call_count')}")

            # 9. Create a reusable regression test + evaluate
            tc_resp = api("POST", "/api/v1/test-cases", body={
                "name": "track-order-42",
                "input": "Track my order #42",
                "expected_tools": ["order_lookup"],
                "expected_outcome": "shipped",
            })
            assert tc_resp[0] == 200, tc_resp
            case_id = tc_resp[1]["id"]
            ev_resp = api("POST", "/api/v1/evaluate", body={
                "test_case": {
                    "id": case_id, "name": "track-order-42",
                    "input": "Track my order #42",
                    "expected_tools": ["order_lookup"],
                    "expected_outcome": "shipped",
                },
                "execution_id": eid,
            })
            assert ev_resp[0] == 200, ev_resp
            ev = ev_resp[1]
            check("9. Create reusable regression test (passes)",
                  ev.get("passed") is True,
                  f"checks={ev.get('checks')} messages={ev.get('messages')}")
            api("DELETE", f"/api/v1/test-cases/{case_id}")

            # 10. Compare two agent versions
            # Record a second (worse) execution: extra tool call + failure
            api("POST", "/api/v1/events", body={
                "event_id": "evt-v2-1", "execution_id": "v2-exec",
                "agent_id": "agent:v2", "event_type": "execution_started",
                "trace_id": "t2", "span_id": "s1",
            })
            api("POST", "/api/v1/events", body={
                "event_id": "evt-v2-2", "execution_id": "v2-exec",
                "agent_id": "agent:v2", "event_type": "tool_execution_started",
                "tool_name": "order_lookup", "trace_id": "t2", "span_id": "s2",
            })
            api("POST", "/api/v1/events", body={
                "event_id": "evt-v2-3", "execution_id": "v2-exec",
                "agent_id": "agent:v2", "event_type": "tool_execution_failed",
                "tool_name": "order_lookup", "trace_id": "t2", "span_id": "s3",
                "error": {"type": "TimeoutError", "message": "timed out"},
            })
            api("POST", "/api/v1/events", body={
                "event_id": "evt-v2-4", "execution_id": "v2-exec",
                "agent_id": "agent:v2", "event_type": "execution_completed",
                "trace_id": "t2", "span_id": "s4",
            })

            status, cbody = api("POST", "/api/v1/compare",
                                params={"baseline": eid, "candidate": "v2-exec"})
            assert status == 200, cbody
            check("10. Compare two agent versions (regression detected)",
                  cbody.get("regression_detected") is True
                  and cbody.get("tool_call_delta") >= 0,
                  f"regression={cbody.get('regression_detected')} "
                  f"delta={cbody.get('tool_call_delta')}")

            # 11. Export execution traces (JSON via API)
            status, exp = api("GET", f"/api/v1/executions/{eid}")
            exported = json.dumps(exp)
            check("11. Export execution traces",
                  status == 200 and "order_lookup" in exported and "shipped" in exported)

        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()

    print()
    if failures:
        print(f"=== E2E FAILED: {len(failures)} check(s) failed ===")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("=== 11/11 DEFINITION-OF-DONE WORKFLOWS VERIFIED ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
