"""Tests for the AgentReplay event schema."""


from agentreplay import (
    AgentEvent,
    ErrorInfo,
    EventType,
    ExecutionRecord,
    SpanContext,
    TokenUsage,
    new_id,
    new_span_id,
    new_trace_id,
    utc_now,
)


def test_event_creation():
    event = AgentEvent(
        event_id="evt-1",
        execution_id="exec-1",
        agent_id="agent:test",
        event_type=EventType.LLM_REQUEST_INITIATED,
        model_id="gpt-4",
        tool_name=None,
        trace_id="trace-1",
        span_id="span-1",
        parent_span_id=None,
    )
    assert event.event_id == "evt-1"
    assert event.execution_id == "exec-1"
    assert event.agent_id == "agent:test"
    assert event.event_type == EventType.LLM_REQUEST_INITIATED
    assert event.model_id == "gpt-4"
    assert event.timestamp is not None


def test_token_usage_known_unknown():
    empty = TokenUsage()
    assert empty.known is False
    used = TokenUsage(prompt_tokens=10, completion_tokens=5, total_tokens=15)
    assert used.known is True


def test_error_info():
    err = ErrorInfo(type="ValueError", message="bad input")
    assert err.type == "ValueError"
    assert err.message == "bad input"


def test_execution_record_properties():
    record = ExecutionRecord(
        execution_id="exec-1",
        agent_id="agent:test",
        started_at=utc_now(),
    )
    assert record.event_count == 0
    assert record.failed_events == []
    assert record.tool_calls == []
    assert record.llm_requests == []


def test_new_ids():
    assert new_id().startswith("evt-")
    assert new_span_id()
    assert new_trace_id()
    assert new_id("exec").startswith("exec-")


def test_span_context():
    sc = SpanContext(trace_id="t", span_id="s", parent_span_id="p")
    assert sc.trace_id == "t"
    assert sc.span_id == "s"
    assert sc.parent_span_id == "p"


def test_event_to_span_context():
    event = AgentEvent(
        event_id="evt-1",
        execution_id="exec-1",
        agent_id="agent:test",
        event_type=EventType.EXECUTION_STARTED,
        trace_id="trace-1",
        span_id="span-1",
        parent_span_id="parent-1",
    )
    sc = event.to_span_context()
    assert sc.trace_id == "trace-1"
    assert sc.span_id == "span-1"
    assert sc.parent_span_id == "parent-1"
