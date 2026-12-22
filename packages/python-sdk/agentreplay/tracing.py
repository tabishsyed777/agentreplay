"""Trace decorator and session context manager.

Provides:

* ``@replay.trace`` -- automatically record an agent function execution.
* ``replay.session(execution_id)`` -- manual event recording within a session.

Both synchronous and asynchronous functions are supported.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

if TYPE_CHECKING:
    from .core import AgentReplay

import functools
import time
from collections.abc import Callable

from .events import (
    AgentEvent,
    ErrorInfo,
    EventType,
    ExecutionRecord,
    TokenUsage,
    new_id,
    new_span_id,
    utc_now,
)
from .recorder import Recorder


class _SpanBuilder:
    """Helper to build child events within a traced execution."""

    def __init__(self, recorder: Recorder, record: ExecutionRecord) -> None:
        self.recorder = recorder
        self.record = record
        self._parent_span: str | None = None

    def _now_ms(self) -> float:
        return time.time() * 1000.0

    def log_event(
        self,
        event_type: EventType | str,
        *,
        tool_name: str | None = None,
        model_id: str | None = None,
        input: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        duration_ms: float | None = None,
        token_usage: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        parent_span_id: str | None = None,
    ) -> AgentEvent:
        parent = parent_span_id if parent_span_id is not None else self._parent_span
        event = AgentEvent(
            event_id=new_id("evt"),
            execution_id=self.record.execution_id,
            agent_id=self.record.agent_id,
            event_type=event_type if isinstance(event_type, EventType) else EventType(event_type),
            timestamp=utc_now(),
            model_id=model_id,
            tool_name=tool_name,
            duration_ms=duration_ms,
            input=input,
            output=output,
            error=ErrorInfo(**error) if error else None,
            token_usage=(
                TokenUsage(**token_usage)
                if token_usage is not None
                else None
            ),
            trace_id=self.record.execution_id,  # reuse execution id as trace id
            span_id=new_span_id(),
            parent_span_id=parent,
            metadata=metadata,
        )
        self.recorder.record_event(event)
        self.record.add_event(event)
        return event

    def start_span(
        self,
        event_type: EventType | str,
        *,
        tool_name: str | None = None,
        model_id: str | None = None,
        input: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> _SpanHandle:
        start = self._now_ms()
        event = self.log_event(
            event_type,
            tool_name=tool_name,
            model_id=model_id,
            input=input,
            metadata=metadata,
        )
        self._parent_span = event.span_id
        return _SpanHandle(self, event.span_id, start)


class _SpanHandle:
    """Returned by ``start_span``; call ``finish`` to record the completed span."""

    def __init__(self, builder: _SpanBuilder, span_id: str, start_ms: float) -> None:
        self.builder = builder
        self.span_id = span_id
        self.start_ms = start_ms

    def finish(
        self,
        *,
        output: dict[str, Any] | None = None,
        error: dict[str, Any] | None = None,
        token_usage: dict[str, Any] | None = None,
    ) -> AgentEvent:
        duration_ms = (time.time() * 1000.0) - self.start_ms
        event_type = (
            EventType.TOOL_EXECUTION_FAILED
            if error
            else EventType.TOOL_EXECUTION_COMPLETED
        )
        return self.builder.log_event(
            event_type,
            tool_name=None,
            output=output,
            error=error,
            duration_ms=duration_ms,
            token_usage=token_usage,
            parent_span_id=self.span_id,
        )


class TraceContext:
    """Context returned by ``AgentReplay.trace`` when used as a context manager."""

    def __init__(self, builder: _SpanBuilder, record: ExecutionRecord) -> None:
        self.builder = builder
        self.record = record
        self._started = False

    def __enter__(self) -> Self:
        self._started = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        # Only record a completion event if none exists yet, so the user's own
        # final execution_completed (with its output) is preserved and not
        # followed by a duplicate blank one.
        already_completed = any(
            e.event_type == EventType.EXECUTION_COMPLETED for e in self.record.events
        )
        if exc is not None:
            if not already_completed:
                self.builder.log_event(
                    EventType.EXECUTION_COMPLETED,
                    error={
                        "type": type(exc).__name__,
                        "message": str(exc),
                    },
                )
            self.builder.record.status = "failed"
            self.builder.record.error = ErrorInfo(
                type=type(exc).__name__,
                message=str(exc),
                traceback=None,
                code=None,
            )
        elif not already_completed:
            self.builder.log_event(EventType.EXECUTION_COMPLETED)
            self.builder.record.status = "completed"
        else:
            # User already logged a successful completion; preserve it.
            self.builder.record.status = "completed"
        self.builder.recorder.finish_execution(
            self.record.execution_id,
            status=self.builder.record.status,
            error=self.builder.record.error,
        )


def _make_sync_trace(
    func: Callable[..., Any],
    replay: AgentReplay,
    *,
    execution_id: str | None = None,
    agent_id: str | None = None,
    project_name: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Callable[..., Any]:
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        exec_id = execution_id or new_id("exec")
        aid = agent_id or replay._default_agent_id
        record = replay.recorder.start_execution(
            exec_id, aid, project_name=project_name or replay.project_name, metadata=metadata
        )
        builder = _SpanBuilder(replay.recorder, record)
        # execution started
        builder.log_event(
            EventType.EXECUTION_STARTED,
            input={"args": _safe_args(args), "kwargs": _safe_kwargs(kwargs)},
        )
        try:
            result = func(*args, **kwargs)
            builder.log_event(EventType.EXECUTION_COMPLETED, output={"result": _safe_value(result)})
            record.status = "completed"
        except Exception as exc:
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
        finally:
            replay.recorder.finish_execution(
                exec_id, status=record.status, error=record.error
            )
        return result

    return wrapper


def _make_async_trace(
    func: Callable[..., Any],
    replay: AgentReplay,
    *,
    execution_id: str | None = None,
    agent_id: str | None = None,
    project_name: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Callable[..., Any]:
    @functools.wraps(func)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        exec_id = execution_id or new_id("exec")
        aid = agent_id or replay._default_agent_id
        record = replay.recorder.start_execution(
            exec_id, aid, project_name=project_name or replay.project_name, metadata=metadata
        )
        builder = _SpanBuilder(replay.recorder, record)
        builder.log_event(
            EventType.EXECUTION_STARTED,
            input={"args": _safe_args(args), "kwargs": _safe_kwargs(kwargs)},
        )
        try:
            result = await func(*args, **kwargs)
            builder.log_event(
                EventType.EXECUTION_COMPLETED, output={"result": _safe_value(result)}
            )
            record.status = "completed"
        except Exception as exc:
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
        finally:
            replay.recorder.finish_execution(
                exec_id, status=record.status, error=record.error
            )
        return result

    return wrapper


def _safe_args(args: tuple[Any, ...]) -> list[str]:
    out: list[str] = []
    for a in args:
        try:
            out.append(repr(a)[:200])
        except Exception as _exc:  # noqa: BLE001
            out.append("<unserializable>")
    return out


def _safe_kwargs(kwargs: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in kwargs.items():
        try:
            out[k] = repr(v)[:200]
        except Exception as _exc:  # noqa: BLE001
            out[k] = "<unserializable>"
    return out


def _safe_value(value: Any) -> str:
    try:
        return repr(value)[:500]
    except Exception as _exc:  # noqa: BLE001
        return "<unserializable>"


class Session:
    """Manual event-recording session within an existing execution."""

    def __init__(self, builder: _SpanBuilder, record: ExecutionRecord) -> None:
        self.builder = builder
        self.record = record

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        already_completed = any(
            e.event_type == EventType.EXECUTION_COMPLETED for e in self.record.events
        )
        if exc is not None:
            if not already_completed:
                self.builder.log_event(
                    EventType.EXECUTION_COMPLETED,
                    error={"type": type(exc).__name__, "message": str(exc)},
                )
            self.builder.record.status = "failed"
            self.builder.record.error = ErrorInfo(
                type=type(exc).__name__,
                message=str(exc),
                traceback=None,
                code=None,
            )
        elif not already_completed:
            self.builder.log_event(EventType.EXECUTION_COMPLETED)
            self.builder.record.status = "completed"
        else:
            # User already logged a successful completion; preserve it.
            self.builder.record.status = "completed"

    def log_event(
        self,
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
    ) -> AgentEvent:
        return self.builder.log_event(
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

    def start_span(
        self,
        event_type: EventType | str,
        *,
        tool: str | None = None,
        model: str | None = None,
        input: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> _SpanHandle:
        return self.builder.start_span(
            event_type,
            tool_name=tool,
            model_id=model,
            input=input,
            metadata=metadata,
        )
