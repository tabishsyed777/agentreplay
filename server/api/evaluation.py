"""Evaluation routes: convert recorded executions into regression test results."""

from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, HTTPException
from replay_engine import Evaluator, TestCase

from ..storage import TestCaseStore

router = APIRouter(prefix="/api/v1")

_sdk: Any = None
_store: TestCaseStore | None = None


def set_sdk(sdk: Any) -> None:
    global _sdk
    _sdk = sdk


def set_store(store: TestCaseStore) -> None:
    global _store
    _store = store


@router.post("/evaluate")
async def evaluate(body: dict[str, Any]) -> dict[str, Any]:
    if _sdk is None:
        raise HTTPException(status_code=500, detail="sdk not configured")
    if _store is None:
        raise HTTPException(status_code=500, detail="test case store not configured")

    test_case_data = body.get("test_case")
    execution_id = body.get("execution_id")
    if not test_case_data or not execution_id:
        raise HTTPException(
            status_code=400,
            detail="test_case and execution_id are required",
        )

    tc = TestCase(
        name=cast(str, test_case_data.get("name", "untitled")),
        input=cast(str, test_case_data.get("input", "")),
        expected_tools=cast(
            list[str], test_case_data.get("expected_tools") or []
        ),
        expected_outcome=cast(str | None, test_case_data.get("expected_outcome")),
        expected_output=cast(Any, test_case_data.get("expected_output")),
        expect_error=bool(test_case_data.get("expect_error", False)),
        error_type=cast(str | None, test_case_data.get("error_type")),
    )

    record = _sdk.recorder.get_execution(execution_id)
    if record is None:
        raise HTTPException(status_code=404, detail="execution not found")

    result = Evaluator().evaluate(tc, record)

    return {
        "test_case": tc.to_dict(),
        "execution_id": record.execution_id,
        "passed": result.passed,
        "checks": result.checks,
        "messages": result.messages,
        "execution_status": result.execution_status,
        "tool_sequence": result.tool_sequence,
        "error": result.error,
    }
