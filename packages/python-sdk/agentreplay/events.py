"""Core event schema for AgentReplay executions.

Defines the structured event model, event types, and span context used to
record AI agent executions. All timestamps are timezone-aware UTC datetimes.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any, cast

from pydantic import BaseModel, Field, field_validator


class EventType(str, Enum):
    """Types of events recorded during an agent execution."""

    EXECUTION_STARTED = "execution_started"
    USER_TASK_RECEIVED = "user_task_received"
    LLM_REQUEST_INITIATED = "llm_request_initiated"
    LLM_RESPONSE_RECEIVED = "llm_response_received"
    TOOL_SELECTED = "tool_selected"
    TOOL_EXECUTION_STARTED = "tool_execution_started"
    TOOL_EXECUTION_COMPLETED = "tool_execution_completed"
    TOOL_EXECUTION_FAILED = "tool_execution_failed"
    AGENT_DECISION_MADE = "agent_decision_made"
    EXECUTION_COMPLETED = "execution_completed"


class SpanContext(BaseModel):
    """OpenTelemetry-compatible trace / span identifiers.

    Every event carries a trace_id (shared across an execution) and a span_id
    (unique to the event), plus an optional parent_span_id for nested spans.
    """

    trace_id: str = Field(
        ..., description="Trace identifier shared across an execution."
    )
    span_id: str = Field(..., description="Span identifier unique to this event.")
    parent_span_id: str | None = Field(
        None, description="Parent span identifier for nested spans."
    )


class TokenUsage(BaseModel):
    """Token usage reported by an LLM provider.

    Values are only populated when the provider actually supplies them. We
    never estimate or fabricate token usage.
    """

    prompt_tokens: int | None = Field(
        None, description="Number of prompt tokens, if reported."
    )
    completion_tokens: int | None = Field(
        None, description="Number of completion tokens, if reported."
    )
    total_tokens: int | None = Field(
        None, description="Total tokens, if reported."
    )

    @property
    def known(self) -> bool:
        return any(
            v is not None for v in (self.prompt_tokens, self.completion_tokens, self.total_tokens)
        )


class ErrorInfo(BaseModel):
    """Structured error information for a failed event."""

    type: str | None = Field(None, description="Exception class name.")
    message: str | None = Field(None, description="Error message.")
    traceback: str | None = Field(None, description="Formatted traceback.")
    code: str | None = Field(None, description="Provider or tool error code.")


class AgentEvent(BaseModel):
    """A single structured event recorded during an agent execution."""

    event_id: str = Field(..., description="Unique identifier for this event.")
    execution_id: str = Field(..., description="Identifier of the parent execution.")
    agent_id: str = Field(..., description="Identifier of the agent that produced the event.")
    event_type: EventType = Field(..., description="Type of event.")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="UTC timestamp when the event occurred.",
    )
    model_id: str | None = Field(
        None, description="LLM model identifier, if applicable."
    )
    tool_name: str | None = Field(
        None, description="Tool name, if the event concerns a tool."
    )
    duration_ms: float | None = Field(
        None, description="Duration of the operation in milliseconds."
    )
    token_usage: TokenUsage | None = Field(
        None, description="Token usage reported by the provider, if any."
    )
    input: dict[str, Any] | None = Field(
        None, description="Structured input to the operation."
    )
    output: dict[str, Any] | None = Field(
        None, description="Structured output of the operation."
    )
    error: ErrorInfo | None = Field(
        None, description="Error information, if the operation failed."
    )
    trace_id: str = Field(..., description="OpenTelemetry trace identifier.")
    span_id: str = Field(..., description="OpenTelemetry span identifier.")
    parent_span_id: str | None = Field(
        None, description="Parent span identifier for nested spans."
    )
    metadata: dict[str, Any] | None = Field(
        None, description="Additional free-form metadata."
    )

    @field_validator("timestamp", mode="before")
    @classmethod
    def _ensure_utc(cls, v: Any) -> datetime:
        if v is None:
            return datetime.now(UTC)
        if isinstance(v, datetime):
            if v.tzinfo is None:
                return v.replace(tzinfo=UTC)
            return v.astimezone(UTC)
        return cast(datetime, v)

    def to_span_context(self) -> SpanContext:
        return SpanContext(
            trace_id=self.trace_id,
            span_id=self.span_id,
            parent_span_id=self.parent_span_id,
        )


class ExecutionRecord(BaseModel):
    """A complete recorded execution, consisting of its events."""

    execution_id: str
    agent_id: str
    project_name: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    status: str = Field(
        "running",
        description="running | completed | failed | cancelled",
    )
    events: list[AgentEvent] = Field(default_factory=list)
    total_duration_ms: float | None = None
    error: ErrorInfo | None = None
    metadata: dict[str, Any] | None = None

    def add_event(self, event: AgentEvent) -> None:
        self.events.append(event)

    @property
    def event_count(self) -> int:
        return len(self.events)

    @property
    def failed_events(self) -> list[AgentEvent]:
        return [e for e in self.events if e.error is not None]

    @property
    def tool_calls(self) -> list[AgentEvent]:
        return [
            e
            for e in self.events
            if e.event_type
            in (
                EventType.TOOL_EXECUTION_STARTED,
                EventType.TOOL_EXECUTION_COMPLETED,
                EventType.TOOL_EXECUTION_FAILED,
            )
        ]

    @property
    def llm_requests(self) -> list[AgentEvent]:
        return [
            e
            for e in self.events
            if e.event_type
            in (EventType.LLM_REQUEST_INITIATED, EventType.LLM_RESPONSE_RECEIVED)
        ]


def new_id(prefix: str = "evt") -> str:
    """Generate a prefixed unique identifier."""
    import uuid

    return f"{prefix}-{uuid.uuid4().hex}"


def new_trace_id() -> str:
    import uuid

    return uuid.uuid4().hex


def new_span_id() -> str:
    import uuid

    return uuid.uuid4().hex[:16]


def utc_now() -> datetime:
    return datetime.now(UTC)
