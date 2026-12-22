"""AgentReplay public API.

The :class:`AgentReplay` class is the main entry point for developers:

.. code-block:: python

    from agentreplay import AgentReplay

    replay = AgentReplay(project_name="my-agent", local=True)

    @replay.trace
    def run_agent(task):
        return my_agent.execute(task)

    run_agent("Research the latest AI developments")
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

_logger = logging.getLogger(__name__)

from .client import _HttpClient
from .events import AgentEvent, ErrorInfo, EventType, ExecutionRecord, new_id
from .recorder import Recorder
from .tracing import (
    Session,
    TraceContext,
    _make_async_trace,
    _make_sync_trace,
    _SpanBuilder,
)


class AgentReplay:
    """Record, replay and evaluate AI agent executions.

    Parameters
    ----------
    project_name:
        Name of the project, used to group executions.
    local:
        When True (default), store executions locally on disk. When False,
        events are also forwarded to a remote server if ``server_url`` is set.
    storage_dir:
        Directory for local storage. Defaults to ``~/.agentreplay/storage``.
    server_url:
        Base URL of the AgentReplay server, for remote ingestion.
    api_key:
        Optional API key for authenticated server requests.
    """

    def __init__(
        self,
        *,
        project_name: str = "default",
        local: bool = True,
        storage_dir: str | None = None,
        server_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.project_name = project_name
        self.local = local
        self.server_url = server_url
        self.api_key = api_key
        self._default_agent_id = f"agent:{project_name}"
        self.recorder: Recorder = Recorder(storage_dir=storage_dir)
        self._client = _HttpClient(server_url, api_key) if server_url else None

    # ------------------------------------------------------------------ trace
    def trace(
        self,
        func: Callable[..., Any] | None = None,
        *,
        execution_id: str | None = None,
        agent_id: str | None = None,
        project_name: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Callable[..., Any] | TraceContext:
        """Decorator (or context-manager factory) that records an execution.

        Usage as decorator::

            @replay.trace
            def run_agent(task):
                return my_agent.execute(task)

        Usage with explicit arguments::

            @replay.trace(execution_id="exec-123", agent_id="agent:research")
            def run_agent(task):
                ...

        As a context manager::

            with replay.trace() as ctx:
                result = my_agent.execute(task)
                ctx.builder.log_event(...)
        """

        def decorator(f: Callable[..., Any]) -> Callable[..., Any]:
            if inspect_is_async(f):
                return _make_async_trace(
                    f, self,
                    execution_id=execution_id,
                    agent_id=agent_id,
                    project_name=project_name,
                    metadata=metadata,
                )
            return _make_sync_trace(
                f, self,
                execution_id=execution_id,
                agent_id=agent_id,
                project_name=project_name,
                metadata=metadata,
            )

        if func is not None:
            return decorator(func)
        # Returned when used as ``with replay.trace() as ctx:``
        exec_id = execution_id or new_id("exec")
        aid = agent_id or self._default_agent_id
        record = self.recorder.start_execution(
            exec_id, aid, project_name=project_name or self.project_name, metadata=metadata
        )
        builder = _SpanBuilder(self.recorder, record)
        builder.log_event(EventType.EXECUTION_STARTED)
        return TraceContext(builder, record)

    # ------------------------------------------------------------------ session
    @contextmanager
    def session(
        self,
        execution_id: str | None = None,
        *,
        agent_id: str | None = None,
        project_name: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Iterator[Session]:
        """Context manager for manual event recording within an execution.

        Usage::

            with replay.session("research-task") as session:
                session.log_event(
                    event_type="tool_call",
                    tool="web_search",
                    input={"query": "AI developments"}
                )
        """
        exec_id = execution_id or new_id("exec")
        aid = agent_id or self._default_agent_id
        record = self.recorder.start_execution(
            exec_id, aid, project_name=project_name or self.project_name, metadata=metadata
        )
        builder = _SpanBuilder(self.recorder, record)
        builder.log_event(EventType.EXECUTION_STARTED)
        sess = Session(builder, record)
        try:
            yield sess
        except Exception as exc:
            already_completed = any(
                e.event_type == EventType.EXECUTION_COMPLETED for e in record.events
            )
            if not already_completed:
                builder.log_event(
                    EventType.EXECUTION_COMPLETED,
                    error={"type": type(exc).__name__, "message": str(exc)},
                )
            record.status = "failed"
            record.error = ErrorInfo(
                type=type(exc).__name__,
                message=str(exc),
                traceback=None,
                code=None,
            )
            raise
        else:
            already_completed = any(
                e.event_type == EventType.EXECUTION_COMPLETED for e in record.events
            )
            if not already_completed:
                builder.log_event(EventType.EXECUTION_COMPLETED)
            record.status = "completed"
        finally:
            self.recorder.finish_execution(
                exec_id, status=record.status, error=record.error
            )

    # ------------------------------------------------------------------ events
    def log_event(
        self,
        execution_id: str,
        event_type: EventType | str,
        *,
        tool: str | None = None,
        model: str | None = None,
        input: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        duration_ms: float | None = None,
        token_usage: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AgentEvent | None:
        """Log a single event to an existing execution."""
        record = self.recorder.get_execution(execution_id)
        if record is None:
            return None
        builder = _SpanBuilder(self.recorder, record)
        event = builder.log_event(
            event_type,
            tool_name=tool,
            model_id=model,
            input=input,
            output=output,
            error=error,
            duration_ms=duration_ms,
            token_usage=token_usage,
            metadata=metadata,
        )
        self._maybe_remote(event)
        return event

    def get_execution(self, execution_id: str) -> ExecutionRecord | None:
        return self.recorder.get_execution(execution_id)

    def list_executions(
        self,
        agent_id: str | None = None,
        project_name: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ExecutionRecord]:
        return self.recorder.list_executions(
            agent_id=agent_id,
            project_name=project_name,
            status=status,
            limit=limit,
            offset=offset,
        )

    def delete_execution(self, execution_id: str) -> bool:
        return self.recorder.delete_execution(execution_id)

    # ------------------------------------------------------------------ remote
    def _maybe_remote(self, event: AgentEvent) -> None:
        if self._client is not None:
            # _HttpClient.send_event swallows remote failures internally
            # so local recording is never blocked by a remote outage.
            self._client.send_event(event)

    def close(self) -> None:
        self.recorder.close()


def inspect_is_async(func: Callable[..., Any]) -> bool:
    return asyncio.iscoroutinefunction(func) or inspect.isasyncgenfunction(func)


__all__ = ["AgentReplay"]
