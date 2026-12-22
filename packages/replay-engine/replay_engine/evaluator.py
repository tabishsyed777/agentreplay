"""Agent evaluation engine.

Converts recorded executions into reusable test cases and evaluates them
against expected outcomes. Supports output checks, tool selection checks,
structured validation, error detection, custom evaluation functions and
regression testing.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, cast

from agentreplay import EventType, ExecutionRecord


@dataclass
class TestCase:
    """A reusable test case derived from a recorded execution."""

    __test__ = False  # Prevent pytest from collecting this dataclass as a test class.

    name: str
    input: str
    expected_tools: list[str] = field(default_factory=list)
    expected_outcome: str | None = None
    expected_output: Any | None = None
    expect_error: bool = False
    error_type: str | None = None
    custom_eval: Callable[[ExecutionRecord, dict[str, Any]], bool] | None = None
    metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "input": self.input,
            "expected_tools": self.expected_tools,
            "expected_outcome": self.expected_outcome,
            "expected_output": self.expected_output,
            "expect_error": self.expect_error,
            "error_type": self.error_type,
            "metadata": self.metadata,
        }


@dataclass
class EvaluationResult:
    test_case: TestCase
    execution_id: str
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)
    execution_status: str = ""
    tool_sequence: list[str] = field(default_factory=list)
    error: dict[str, Any] | None = None


class Evaluator:
    """Evaluates recorded executions against test cases."""

    def evaluate(self, test_case: TestCase, record: ExecutionRecord) -> EvaluationResult:
        checks: dict[str, bool] = {}
        messages: list[str] = []

        # 1. Task completion / status
        completed = record.status == "completed" or any(
            e.event_type == EventType.EXECUTION_COMPLETED for e in record.events
        )
        failed = record.status == "failed"
        checks["execution_completed"] = completed
        if test_case.expect_error:
            checks["execution_completed"] = failed
        if completed:
            messages.append("execution completed successfully")
        elif failed:
            messages.append("execution failed")

        # 2. Expected error
        if test_case.expect_error:
            has_error = len(record.failed_events) > 0
            checks["error_occurred"] = has_error
            if has_error:
                messages.append(f"{len(record.failed_events)} error event(s) recorded")
                if test_case.error_type:
                    first_err = record.failed_events[0].error
                    checks["error_type_matches"] = (
                        first_err is not None
                        and first_err.type is not None
                        and first_err.type == test_case.error_type
                    )
            else:
                messages.append("expected an error but none occurred")

        # 3. Tool selection
        tools_used: list[str] = [
            e.tool_name
            for e in record.events
            if e.tool_name is not None
            and e.event_type == EventType.TOOL_EXECUTION_STARTED
        ]
        if test_case.expected_tools:
            checks["expected_tools_used"] = all(
                t in tools_used for t in test_case.expected_tools
            )
            missing = [t for t in test_case.expected_tools if t not in tools_used]
            if missing:
                messages.append(f"expected tools not used: {missing}")
        else:
            checks["expected_tools_used"] = True

        # 4. Expected output
        if test_case.expected_output is not None:
            final_output = self._final_output(record)
            checks["output_matches"] = final_output == test_case.expected_output
            if not checks["output_matches"]:
                messages.append("final output does not match expected output")

        # 5. Expected outcome (substring check on textual output)
        if test_case.expected_outcome is not None:
            final_output = self._final_output(record)
            textual = str(final_output) if final_output is not None else ""
            checks["outcome_contained"] = test_case.expected_outcome in textual
            if not checks["outcome_contained"]:
                messages.append(f"expected outcome not found: {test_case.expected_outcome}")

        # 6. Custom evaluation function
        if test_case.custom_eval is not None:
            try:
                checks["custom_eval"] = bool(
                    test_case.custom_eval(record, test_case.to_dict())
                )
            except Exception:  # noqa: BLE001
                checks["custom_eval"] = False
                messages.append("custom evaluation function raised an exception")

        passed = all(checks.values())

        error_info: dict[str, Any] | None = None
        if record.failed_events:
            first_error = record.failed_events[0].error
            if first_error is not None:
                error_info = first_error.model_dump()

        return EvaluationResult(
            test_case=test_case,
            execution_id=record.execution_id,
            passed=passed,
            checks=checks,
            messages=messages,
            execution_status=record.status,
            tool_sequence=tools_used,
            error=error_info,
        )

    def evaluate_by_id(
        self,
        test_case: TestCase,
        execution_id: str,
        storage: Any,
    ) -> EvaluationResult:
        record = self._get_record(storage, execution_id)
        if record is None:
            return EvaluationResult(
                test_case=test_case,
                execution_id=execution_id,
                passed=False,
                messages=["execution not found"],
            )
        return self.evaluate(test_case, record)

    def run_suite(
        self,
        test_cases: list[TestCase],
        execution_id: str,
        storage: Any,
    ) -> list[EvaluationResult]:
        return [self.evaluate_by_id(tc, execution_id, storage) for tc in test_cases]

    @staticmethod
    def _final_output(record: ExecutionRecord) -> Any:
        # Only the terminal EXECUTION_COMPLETED event carries the final result.
        # Do not fall back to intermediate events (e.g. agent_decision_made),
        # otherwise an unrelated output would be compared against the outcome.
        for e in reversed(record.events):
            if e.event_type == EventType.EXECUTION_COMPLETED and e.output:
                output = e.output
                if isinstance(output, dict):
                    return output.get("result")
                return output
        return None

    @staticmethod
    def _get_record(storage: Any, execution_id: str) -> ExecutionRecord | None:
        if hasattr(storage, "get_execution"):
            return cast(
                ExecutionRecord | None, storage.get_execution(execution_id)
            )
        return None
