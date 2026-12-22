"""Integration tests for the AgentReplay FastAPI server."""

from __future__ import annotations

import os
import tempfile
from typing import Any

os.environ["AGENTREPLAY_STORAGE_DIR"] = tempfile.mkdtemp(prefix="agentreplay-test-")

from fastapi.testclient import TestClient

from server.main import app


def _post_event(
    client: TestClient,
    execution_id: str = "exec-srv-1",
    event_type: str = "execution_started",
    tool: str | None = None,
    payload: dict[str, Any] | None = None,
) -> Any:
    body: dict[str, Any] = {
        "event_id": f"evt-{event_type}-1",
        "execution_id": execution_id,
        "agent_id": "agent:test",
        "event_type": event_type,
        "trace_id": "trace-1",
        "span_id": f"span-{event_type}-1",
    }
    if tool is not None:
        body["tool_name"] = tool
    if payload is not None:
        body["output"] = payload
    return client.post("/api/v1/events", json=body)


def test_health() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_ingest_and_list_events() -> None:
    client = TestClient(app)
    exec_id = "exec-srv-2"
    r1 = _post_event(client, exec_id, "execution_started")
    assert r1.status_code == 200
    _post_event(client, exec_id, "llm_request_initiated")
    # override event_id for second
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-llm-1",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "llm_request_initiated",
            "trace_id": "trace-1",
            "span_id": "span-llm-1",
        },
    )

    resp = client.get(f"/api/v1/events?execution_id={exec_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["execution_id"] == exec_id
    assert body["count"] >= 2


def test_get_execution() -> None:
    client = TestClient(app)
    exec_id = "exec-srv-3"
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-start-1",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "execution_started",
            "trace_id": "trace-1",
            "span_id": "span-start-1",
        },
    )
    resp = client.get(f"/api/v1/executions/{exec_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["execution_id"] == exec_id
    assert body["status"] == "running"
    assert body["event_count"] >= 1


def test_list_executions() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/executions")
    assert resp.status_code == 200
    assert "executions" in resp.json()


def test_replay_endpoint() -> None:
    client = TestClient(app)
    exec_id = "exec-srv-replay"
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-r-1",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "execution_started",
            "trace_id": "trace-1",
            "span_id": "span-r-1",
        },
    )
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-r-2",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "tool_execution_started",
            "tool_name": "web_search",
            "trace_id": "trace-1",
            "span_id": "span-r-2",
            "input": {"query": "test"},
        },
    )
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-r-3",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "tool_execution_completed",
            "tool_name": "web_search",
            "trace_id": "trace-1",
            "span_id": "span-r-3",
            "output": {"results": []},
        },
    )
    client.post(
        "/api/v1/events",
        json={
            "event_id": "evt-r-3",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": "execution_completed",
            "trace_id": "trace-1",
            "span_id": "span-r-3",
            "output": {"result": "ok"},
        },
    )

    resp = client.post(f"/api/v1/replay/{exec_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["external_operations_executed"] is False
    assert body["mode"] == "deterministic"
    assert body["tool_call_count"] >= 1


def test_compare_endpoint() -> None:
    client = TestClient(app)
    base = "exec-srv-base"
    cand = "exec-srv-cand"
    seq = 0
    for eid, tools in ((base, ["web_search"]), (cand, ["web_search", "web_search"])):
        seq += 1
        client.post(
            "/api/v1/events",
            json={
                "event_id": f"evt-c-{eid}-start-{seq}",
                "execution_id": eid,
                "agent_id": "agent:test",
                "event_type": "execution_started",
                "trace_id": "t",
                "span_id": "s1",
            },
        )
        for i, tool in enumerate(tools):
            client.post(
                "/api/v1/events",
                json={
                    "event_id": f"evt-c-{eid}-tool-{seq}-{i}",
                    "execution_id": eid,
                    "agent_id": "agent:test",
                    "event_type": "tool_execution_started",
                    "tool_name": tool,
                    "trace_id": "t",
                    "span_id": f"s-{tool}-{i}",
                },
            )
        seq += 1
        client.post(
            "/api/v1/events",
            json={
                "event_id": f"evt-c-{eid}-end-{seq}",
                "execution_id": eid,
                "agent_id": "agent:test",
                "event_type": "execution_completed",
                "trace_id": "t",
                "span_id": "s99",
                "output": {"result": "ok"},
            },
        )

    resp = client.post("/api/v1/compare", params={"baseline": base, "candidate": cand})
    assert resp.status_code == 200
    body = resp.json()
    assert body["regression_detected"] is True  # more tool calls
    assert body["tool_call_delta"] == 1


def test_test_cases_crud() -> None:
    client = TestClient(app)
    # create
    resp = client.post(
        "/api/v1/test-cases",
        json={
            "name": "tc-track-order",
            "input": "Track my order",
            "expected_tools": ["order_lookup"],
            "expected_outcome": "shipped",
        },
    )
    assert resp.status_code == 200, resp.text
    created = resp.json()
    assert created["name"] == "tc-track-order"
    case_id = created["id"]

    # list
    resp = client.get("/api/v1/test-cases")
    assert resp.status_code == 200
    assert any(tc["id"] == case_id for tc in resp.json()["test_cases"])

    # delete
    resp = client.delete(f"/api/v1/test-cases/{case_id}")
    assert resp.status_code == 200
    resp = client.get("/api/v1/test-cases")
    assert all(tc["id"] != case_id for tc in resp.json()["test_cases"])


def test_evaluate_against_execution() -> None:
    client = TestClient(app)
    exec_id = "exec-eval-1"

    # Record a successful execution that uses order_lookup and ends "shipped".
    events: list[tuple[str, str | None, dict[str, Any] | None]] = [
        ("execution_started", None, None),
        ("tool_execution_started", "order_lookup", {"order_id": "123"}),
        ("tool_execution_completed", "order_lookup", {"status": "shipped"}),
        ("execution_completed", None, {"result": "Order #123 is shipped"}),
    ]
    for i, (et, tool, payload) in enumerate(events):
        body: dict[str, Any] = {
            "event_id": f"evt-eval-{i}",
            "execution_id": exec_id,
            "agent_id": "agent:test",
            "event_type": et,
            "trace_id": "t",
            "span_id": f"s-{i}",
        }
        if tool:
            body["tool_name"] = tool
        if payload is not None:
            body["output"] = payload
        client.post("/api/v1/events", json=body)

    # Create a test case expecting order_lookup and outcome "shipped".
    resp = client.post(
        "/api/v1/test-cases",
        json={
            "name": "tc-track-order",
            "input": "Track my order",
            "expected_tools": ["order_lookup"],
            "expected_outcome": "shipped",
        },
    )
    assert resp.status_code == 200
    case_id = resp.json()["id"]

    # Run evaluation with the full test case definition.
    resp = client.post(
        "/api/v1/evaluate",
        json={
            "test_case": {
                "id": case_id,
                "name": "tc-track-order",
                "input": "Track my order",
                "expected_tools": ["order_lookup"],
                "expected_outcome": "shipped",
            },
            "execution_id": exec_id,
        },
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()
    assert result["passed"] is True, result
    assert result["checks"].get("expected_tools_used") is True
    assert result["checks"].get("outcome_contained") is True

    # cleanup
    client.delete(f"/api/v1/test-cases/{case_id}")
