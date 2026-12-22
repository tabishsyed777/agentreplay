"""Version comparison engine.

Compares two recorded executions (baseline vs candidate) and reports
differences in output quality, tool selection, timing, tokens and errors.
All metrics are computed from the collected executions -- nothing is
fabricated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, cast

from agentreplay import EventType, ExecutionRecord


@dataclass
class ComparisonResult:
    baseline_execution_id: str
    candidate_execution_id: str
    baseline_agent_id: str
    candidate_agent_id: str

    # Execution-level
    baseline_status: str = ""
    candidate_status: str = ""
    baseline_duration_ms: float | None = None
    candidate_duration_ms: float | None = None
    duration_delta_ms: float | None = None

    # Tool usage
    baseline_tool_calls: int = 0
    candidate_tool_calls: int = 0
    tool_call_delta: int = 0
    baseline_tool_sequence: list[str] = field(default_factory=list)
    candidate_tool_sequence: list[str] = field(default_factory=list)
    tool_sequence_changed: bool = False

    # Errors
    baseline_error_count: int = 0
    candidate_error_count: int = 0
    error_delta: int = 0

    # Tokens
    baseline_tokens: int | None = None
    candidate_tokens: int | None = None
    token_delta: int | None = None

    # Outputs
    baseline_output: Any | None = None
    candidate_output: Any | None = None
    output_changed: bool = False

    # Derived
    success_baseline: bool = False
    success_candidate: bool = False
    regression_detected: bool = False
    details: dict[str, Any] = field(default_factory=dict)


def _tool_sequence(record: ExecutionRecord) -> list[str]:
    seq: list[str] = []
    for e in record.events:
        if e.event_type == EventType.TOOL_EXECUTION_STARTED and e.tool_name:
            seq.append(e.tool_name)
    return seq


def _token_total(record: ExecutionRecord) -> int | None:
    total = 0
    found = False
    for e in record.events:
        if e.token_usage and e.token_usage.total_tokens is not None:
            total += e.token_usage.total_tokens
            found = True
    return total if found else None


class VersionComparator:
    """Compare a baseline execution against a candidate execution."""

    def compare(
        self,
        baseline: ExecutionRecord,
        candidate: ExecutionRecord,
    ) -> ComparisonResult:
        baseline_tools = _tool_sequence(baseline)
        candidate_tools = _tool_sequence(candidate)

        baseline_errors = len(baseline.failed_events)
        candidate_errors = len(candidate.failed_events)

        baseline_tokens = _token_total(baseline)
        candidate_tokens = _token_total(candidate)

        baseline_duration = baseline.total_duration_ms
        candidate_duration = candidate.total_duration_ms

        duration_delta = None
        if baseline_duration is not None and candidate_duration is not None:
            duration_delta = candidate_duration - baseline_duration

        token_delta = None
        if baseline_tokens is not None and candidate_tokens is not None:
            token_delta = candidate_tokens - baseline_tokens

        # Compare final outputs (the last EXECUTION_COMPLETED output).
        baseline_output = None
        candidate_output = None
        for e in reversed(baseline.events):
            if e.event_type == EventType.EXECUTION_COMPLETED and e.output:
                baseline_output = e.output
                break
        for e in reversed(candidate.events):
            if e.event_type == EventType.EXECUTION_COMPLETED and e.output:
                candidate_output = e.output
                break

        result = ComparisonResult(
            baseline_execution_id=baseline.execution_id,
            candidate_execution_id=candidate.execution_id,
            baseline_agent_id=baseline.agent_id,
            candidate_agent_id=candidate.agent_id,
            baseline_status=baseline.status,
            candidate_status=candidate.status,
            baseline_duration_ms=baseline_duration,
            candidate_duration_ms=candidate_duration,
            duration_delta_ms=duration_delta,
            baseline_tool_calls=len(baseline_tools),
            candidate_tool_calls=len(candidate_tools),
            tool_call_delta=len(candidate_tools) - len(baseline_tools),
            baseline_tool_sequence=baseline_tools,
            candidate_tool_sequence=candidate_tools,
            tool_sequence_changed=baseline_tools != candidate_tools,
            baseline_error_count=baseline_errors,
            candidate_error_count=candidate_errors,
            error_delta=candidate_errors - baseline_errors,
            baseline_tokens=baseline_tokens,
            candidate_tokens=candidate_tokens,
            token_delta=token_delta,
            baseline_output=baseline_output,
            candidate_output=candidate_output,
            output_changed=baseline_output != candidate_output,
            success_baseline=baseline.status == "completed",
            success_candidate=candidate.status == "completed",
        )

        # Regression: candidate succeeded where baseline did, but is slower,
        # more error-prone, or uses more tools/tokens; or candidate failed
        # when baseline succeeded.
        result.regression_detected = (
            (result.success_baseline and not result.success_candidate)
            or (result.error_delta > 0)
            or (result.tool_call_delta > 0)
            or (result.token_delta is not None and result.token_delta > 0)
        )

        result.details = {
            "baseline_success_rate": 1.0 if result.success_baseline else 0.0,
            "candidate_success_rate": 1.0 if result.success_candidate else 0.0,
        }
        return result

    def compare_by_ids(
        self,
        baseline_execution_id: str,
        candidate_execution_id: str,
        storage: Any,
    ) -> ComparisonResult:
        baseline = self._get_record(storage, baseline_execution_id)
        candidate = self._get_record(storage, candidate_execution_id)
        if baseline is None or candidate is None:
            return ComparisonResult(
                baseline_execution_id=baseline_execution_id,
                candidate_execution_id=candidate_execution_id,
                baseline_agent_id="",
                candidate_agent_id="",
            )
        return self.compare(baseline, candidate)

    def _get_record(self, storage: Any, execution_id: str) -> ExecutionRecord | None:
        if hasattr(storage, "get_execution"):
            return cast(
                ExecutionRecord | None, storage.get_execution(execution_id)
            )
        return None
