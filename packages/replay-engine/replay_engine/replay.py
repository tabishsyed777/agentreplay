"""Deterministic replay engine.

Reconstructs a recorded agent execution by replaying the recorded tool inputs
and outputs. No real external operations are executed -- tool results are
taken verbatim from the recording.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, cast

from agentreplay import (
    EventType,
    ExecutionRecord,
)


@dataclass
class ReplayStep:
    """A single reconstructed step of a replayed execution."""

    step: int
    event_type: str
    tool_name: str | None = None
    model_id: str | None = None
    input: dict[str, Any] | None = None
    output: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    duration_ms: float | None = None
    timestamp: str | None = None


@dataclass
class ReplayResult:
    """Result of a deterministic replay."""

    execution_id: str
    agent_id: str
    mode: str = "deterministic"
    status: str = "completed"
    steps: list[ReplayStep] = field(default_factory=list)
    tool_call_count: int = 0
    error_count: int = 0
    total_duration_ms: float | None = None
    external_operations_executed: bool = False
    summary: dict[str, Any] = field(default_factory=dict)


class DeterministicReplayEngine:
    """Replays a recorded execution without touching external systems.

    The engine walks the recorded events in chronological order and rebuilds
    the execution path from the recorded tool inputs/outputs. Tool calls are
    *not* re-executed against real APIs; their recorded outputs are reused.
    """

    def __init__(self, storage: Any) -> None:
        """storage: an object with ``get_execution(execution_id)`` returning
        an ExecutionRecord (e.g. an AgentReplay recorder or SDK instance)."""
        self.storage = storage

    def replay(self, execution_id: str) -> ReplayResult:
        record = self._get_record(execution_id)
        if record is None:
            return ReplayResult(
                execution_id=execution_id,
                agent_id="",
                status="not_found",
                external_operations_executed=False,
                summary={"error": "execution not found"},
            )

        steps: list[ReplayStep] = []
        tool_call_count = 0
        error_count = 0

        for event in record.events:
            step = ReplayStep(
                step=len(steps) + 1,
                event_type=event.event_type.value,
                tool_name=event.tool_name,
                model_id=event.model_id,
                input=event.input,
                output=event.output,
                error=event.error.model_dump() if event.error else None,
                duration_ms=event.duration_ms,
                timestamp=event.timestamp.isoformat(),
            )
            steps.append(step)

            # Count one tool invocation once: a tool call is identified by its
            # TOOL_EXECUTION_STARTED event. COMPLETED/FAILED are the same
            # invocation's terminal events, so counting them too would
            # double-count a single tool call.
            if event.event_type == EventType.TOOL_EXECUTION_STARTED:
                tool_call_count += 1
            if event.error is not None:
                error_count += 1

        total_duration = None
        if record.total_duration_ms is not None:
            total_duration = record.total_duration_ms
        elif record.ended_at and record.started_at:
            total_duration = (record.ended_at - record.started_at).total_seconds() * 1000.0

        return ReplayResult(
            execution_id=record.execution_id,
            agent_id=record.agent_id,
            mode="deterministic",
            status=record.status,
            steps=steps,
            tool_call_count=tool_call_count,
            error_count=error_count,
            total_duration_ms=total_duration,
            external_operations_executed=False,
            summary={
                "event_count": len(record.events),
                "tool_call_count": tool_call_count,
                "error_count": error_count,
                "reconstruction": "from_recorded_inputs_outputs",
            },
        )

    def _get_record(self, execution_id: str) -> ExecutionRecord | None:
        if hasattr(self.storage, "get_execution"):
            return cast(
                ExecutionRecord | None, self.storage.get_execution(execution_id)
            )
        return None
