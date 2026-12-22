"""Tests for version comparison and evaluation engine."""

from agentreplay import (
    AgentEvent,
    ErrorInfo,
    EventType,
    ExecutionRecord,
    utc_now,
)
from replay_engine import ComparisonResult, Evaluator, TestCase, VersionComparator


def _make_record(execution_id, status="completed", tools=None, error=False):
    events = [
        AgentEvent(
            event_id="evt-1",
            execution_id=execution_id,
            agent_id="agent:v1",
            event_type=EventType.EXECUTION_STARTED,
            trace_id="t",
            span_id="s1",
        )
    ]
    if tools:
        for tool in tools:
            events.append(
                AgentEvent(
                    event_id=f"evt-{tool}",
                    execution_id=execution_id,
                    agent_id="agent:v1",
                    event_type=EventType.TOOL_EXECUTION_STARTED,
                    tool_name=tool,
                    trace_id="t",
                    span_id=f"s{tool}",
                )
            )
    if error:
        events.append(
            AgentEvent(
                event_id="evt-err",
                execution_id=execution_id,
                agent_id="agent:v1",
                event_type=EventType.TOOL_EXECUTION_FAILED,
                tool_name="web_search",
                trace_id="t",
                span_id="s-err",
                error=ErrorInfo(type="TimeoutError", message="timed out"),
            )
        )
    events.append(
        AgentEvent(
            event_id="evt-99",
            execution_id=execution_id,
            agent_id="agent:v1",
            event_type=EventType.EXECUTION_COMPLETED,
            trace_id="t",
            span_id="s99",
            output={"result": "done"},
        )
    )
    return ExecutionRecord(
        execution_id=execution_id,
        agent_id="agent:v1",
        started_at=utc_now(),
        ended_at=utc_now(),
        status=status,
        events=events,
    )


def test_comparison_basic():
    baseline = _make_record("base-1", tools=["web_search"])
    candidate = _make_record("cand-1", tools=["web_search", "web_search"])
    comp = VersionComparator().compare(baseline, candidate)
    assert isinstance(comp, ComparisonResult)
    assert comp.baseline_tool_calls == 1
    assert comp.candidate_tool_calls == 2
    assert comp.tool_call_delta == 1
    assert comp.tool_sequence_changed is True


def test_comparison_regression_when_candidate_fails():
    baseline = _make_record("base-2", status="completed")
    candidate = _make_record("cand-2", status="failed")
    comp = VersionComparator().compare(baseline, candidate)
    assert comp.regression_detected is True
    assert comp.success_baseline is True
    assert comp.success_candidate is False


def test_evaluator_tool_checks():
    record = _make_record("exec-eval", tools=["order_lookup"])
    tc = TestCase(
        name="track-order",
        input="Track my order",
        expected_tools=["order_lookup"],
        expected_outcome="done",
    )
    result = Evaluator().evaluate(tc, record)
    assert result.passed is True
    assert result.checks.get("expected_tools_used") is True
    assert result.checks.get("outcome_contained") is True


def test_evaluator_missing_tool_fails():
    record = _make_record("exec-eval2", tools=["web_search"])
    tc = TestCase(
        name="track-order",
        input="Track my order",
        expected_tools=["order_lookup"],
    )
    result = Evaluator().evaluate(tc, record)
    assert result.passed is False
    assert result.checks.get("expected_tools_used") is False
