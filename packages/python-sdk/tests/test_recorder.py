"""Tests for the local recorder (SQLite storage)."""

import tempfile

import pytest
from agentreplay import (
    AgentEvent,
    ErrorInfo,
    EventType,
    Recorder,
    new_id,
)


@pytest.fixture
def tmp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture
def recorder(tmp_dir):
    return Recorder(storage_dir=tmp_dir)


def test_start_and_finish_execution(recorder):
    exec_id = new_id("exec")
    record = recorder.start_execution(exec_id, "agent:test", project_name="proj")
    assert record.execution_id == exec_id
    assert record.status == "running"

    finished = recorder.finish_execution(exec_id, status="completed")
    assert finished is not None
    assert finished.status == "completed"
    assert finished.ended_at is not None


def test_record_event_and_get_execution(recorder):
    exec_id = new_id("exec")
    recorder.start_execution(exec_id, "agent:test", project_name="proj")

    event = AgentEvent(
        event_id=new_id("evt"),
        execution_id=exec_id,
        agent_id="agent:test",
        event_type=EventType.TOOL_EXECUTION_COMPLETED,
        tool_name="web_search",
        trace_id="trace-1",
        span_id="span-1",
        output={"results": []},
    )
    recorder.record_event(event)

    record = recorder.get_execution(exec_id)
    assert record is not None
    assert record.event_count == 1
    assert record.events[0].tool_name == "web_search"
    assert record.events[0].output == {"results": []}


def test_list_executions(recorder):
    recorder.start_execution(new_id("exec"), "agent:a", project_name="p1")
    recorder.start_execution(new_id("exec"), "agent:b", project_name="p2")
    recorder.start_execution(new_id("exec"), "agent:a", project_name="p1")

    all_execs = recorder.list_executions()
    assert len(all_execs) == 3

    by_agent = recorder.list_executions(agent_id="agent:a")
    assert len(by_agent) == 2

    by_project = recorder.list_executions(project_name="p1")
    assert len(by_project) == 2


def test_get_missing_execution(recorder):
    assert recorder.get_execution("does-not-exist") is None


def test_delete_execution(recorder):
    exec_id = new_id("exec")
    recorder.start_execution(exec_id, "agent:test")
    assert recorder.delete_execution(exec_id) is True
    assert recorder.get_execution(exec_id) is None
    assert recorder.delete_execution(exec_id) is False


def test_finish_with_error(recorder):
    exec_id = new_id("exec")
    recorder.start_execution(exec_id, "agent:test")
    finished = recorder.finish_execution(
        exec_id,
        status="failed",
        error=ErrorInfo(type="ValueError", message="boom", traceback=None, code=None),
    )
    assert finished.status == "failed"
    assert finished.error is not None
    assert finished.error.type == "ValueError"


def test_event_with_error_info(recorder):
    exec_id = new_id("exec")
    recorder.start_execution(exec_id, "agent:test")
    event = AgentEvent(
        event_id=new_id("evt"),
        execution_id=exec_id,
        agent_id="agent:test",
        event_type=EventType.TOOL_EXECUTION_FAILED,
        tool_name="web_search",
        trace_id="trace-1",
        span_id="span-1",
        error=ErrorInfo(type="TimeoutError", message="timed out"),
    )
    recorder.record_event(event)
    record = recorder.get_execution(exec_id)
    assert len(record.failed_events) == 1
    assert record.failed_events[0].error.type == "TimeoutError"
