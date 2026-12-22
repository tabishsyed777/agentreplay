"""Tests for the deterministic replay engine."""

from agentreplay import (
    AgentEvent,
    ErrorInfo,
    EventType,
    ExecutionRecord,
    utc_now,
)
from replay_engine import DeterministicReplayEngine, ReplayResult


class FakeStorage:
    def __init__(self):
        self.records = {}

    def add(self, record: ExecutionRecord):
        self.records[record.execution_id] = record

    def get_execution(self, execution_id: str):
        return self.records.get(execution_id)


def _make_record(execution_id="exec-1", status="completed", with_error=False):
    events = [
        AgentEvent(
            event_id="evt-1",
            execution_id=execution_id,
            agent_id="agent:test",
            event_type=EventType.EXECUTION_STARTED,
            trace_id="trace-1",
            span_id="span-1",
        ),
        AgentEvent(
            event_id="evt-2",
            execution_id=execution_id,
            agent_id="agent:test",
            event_type=EventType.LLM_REQUEST_INITIATED,
            model_id="gpt-4",
            trace_id="trace-1",
            span_id="span-2",
            parent_span_id="span-1",
            input={"messages": [{"role": "user", "content": "hi"}]},
        ),
        AgentEvent(
            event_id="evt-3",
            execution_id=execution_id,
            agent_id="agent:test",
            event_type=EventType.TOOL_EXECUTION_STARTED,
            tool_name="web_search",
            trace_id="trace-1",
            span_id="span-3",
            parent_span_id="span-1",
            input={"query": "AI"},
        ),
        AgentEvent(
            event_id="evt-4",
            execution_id=execution_id,
            agent_id="agent:test",
            event_type=EventType.TOOL_EXECUTION_COMPLETED,
            tool_name="web_search",
            trace_id="trace-1",
            span_id="span-4",
            parent_span_id="span-3",
            output={"results": ["a", "b"]},
        ),
    ]
    if with_error:
        events.append(
            AgentEvent(
                event_id="evt-5",
                execution_id=execution_id,
                agent_id="agent:test",
                event_type=EventType.TOOL_EXECUTION_FAILED,
                tool_name="web_search",
                trace_id="trace-1",
                span_id="span-5",
                parent_span_id="span-1",
                error=ErrorInfo(type="TimeoutError", message="timed out"),
            )
        )
    events.append(
        AgentEvent(
            event_id="evt-99",
            execution_id=execution_id,
            agent_id="agent:test",
            event_type=EventType.EXECUTION_COMPLETED,
            trace_id="trace-1",
            span_id="span-99",
            parent_span_id="span-1",
            output={"result": "done"},
        )
    )
    return ExecutionRecord(
        execution_id=execution_id,
        agent_id="agent:test",
        started_at=utc_now(),
        ended_at=utc_now(),
        status=status,
        events=events,
    )


def test_replay_reconstructs_without_external_ops():
    storage = FakeStorage()
    record = _make_record()
    storage.add(record)
    engine = DeterministicReplayEngine(storage)
    result = engine.replay("exec-1")

    assert isinstance(result, ReplayResult)
    assert result.external_operations_executed is False
    assert result.mode == "deterministic"
    assert result.status == "completed"
    # One tool invocation counts once (STARTED only; COMPLETED is the same
    # invocation's terminal event).
    assert result.tool_call_count == 1
    assert result.error_count == 0
    assert len(result.steps) == len(record.events)
    assert result.steps[2].tool_name == "web_search"
    assert result.steps[2].input == {"query": "AI"}
    assert result.steps[3].output == {"results": ["a", "b"]}


def test_replay_counts_errors():
    storage = FakeStorage()
    record = _make_record(status="failed", with_error=True)
    storage.add(record)
    engine = DeterministicReplayEngine(storage)
    result = engine.replay("exec-1")
    assert result.error_count == 1
    assert result.status == "failed"
    assert result.steps[-2].error is not None
    assert result.steps[-2].error["type"] == "TimeoutError"


def test_replay_not_found():
    engine = DeterministicReplayEngine(FakeStorage())
    result = engine.replay("missing")
    assert result.status == "not_found"
    assert result.external_operations_executed is False
