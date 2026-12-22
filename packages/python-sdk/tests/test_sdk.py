"""Tests for the AgentReplay SDK core (trace decorator + session)."""

import tempfile

import pytest
from agentreplay import AgentReplay, EventType


def test_trace_sync_function():
    with tempfile.TemporaryDirectory() as d:
        replay = AgentReplay(project_name="proj", local=True, storage_dir=d)

        @replay.trace
        def run_agent(task):
            return f"result:{task}"

        result = run_agent("hello")
        assert result == "result:hello"

        # find the execution
        executions = replay.list_executions()
        assert len(executions) == 1
        record = executions[0]
        assert record.status == "completed"
        types = [e.event_type for e in record.events]
        assert EventType.EXECUTION_STARTED in types
        assert EventType.EXECUTION_COMPLETED in types


def test_trace_async_function():
    with tempfile.TemporaryDirectory() as d:
        replay = AgentReplay(project_name="proj", local=True, storage_dir=d)

        @replay.trace
        async def run_agent(task):
            return f"async:{task}"

        import asyncio

        result = asyncio.run(run_agent("hi"))
        assert result == "async:hi"

        executions = replay.list_executions()
        assert len(executions) == 1
        assert executions[0].status == "completed"


def test_trace_function_that_fails():
    with tempfile.TemporaryDirectory() as d:
        replay = AgentReplay(project_name="proj", local=True, storage_dir=d)

        @replay.trace
        def run_agent(task):
            raise ValueError("boom")

        with pytest.raises(ValueError):
            run_agent("x")

        executions = replay.list_executions()
        assert len(executions) == 1
        assert executions[0].status == "failed"
        assert executions[0].error is not None
        assert executions[0].error.type == "ValueError"


def test_session_manual_events():
    with tempfile.TemporaryDirectory() as d:
        replay = AgentReplay(project_name="proj", local=True, storage_dir=d)

        with replay.session("research-task") as session:
            session.log_event(
                event_type=EventType.TOOL_EXECUTION_STARTED,
                tool="web_search",
                input={"query": "AI developments"},
            )
            session.log_event(
                event_type=EventType.TOOL_EXECUTION_COMPLETED,
                tool="web_search",
                output={"results": []},
            )

        record = replay.get_execution("research-task")
        assert record is not None
        assert record.status == "completed"
        assert record.event_count >= 3  # started + 2 events + completed
        tools = [e.tool_name for e in record.events if e.tool_name]
        assert tools == ["web_search", "web_search"]


def test_log_event_to_existing_execution():
    with tempfile.TemporaryDirectory() as d:
        replay = AgentReplay(project_name="proj", local=True, storage_dir=d)

        with replay.session("exec-1") as _session:
            pass

        event = replay.log_event(
            "exec-1",
            EventType.AGENT_DECISION_MADE,
            tool=None,
            model="gpt-4",
            output={"decision": "search"},
        )
        assert event is not None
        assert event.event_type == EventType.AGENT_DECISION_MADE

        record = replay.get_execution("exec-1")
        assert any(e.event_type == EventType.AGENT_DECISION_MADE for e in record.events)
