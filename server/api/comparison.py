"""Version comparison route."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from replay_engine import VersionComparator

router = APIRouter(prefix="/api/v1")

_sdk: Any = None


def set_sdk(sdk: Any) -> None:
    global _sdk
    _sdk = sdk


@router.post("/compare")
async def compare_executions(baseline: str, candidate: str) -> dict[str, Any]:
    comp = VersionComparator().compare_by_ids(baseline, candidate, _sdk)
    return {
        "baseline_execution_id": comp.baseline_execution_id,
        "candidate_execution_id": comp.candidate_execution_id,
        "baseline_status": comp.baseline_status,
        "candidate_status": comp.candidate_status,
        "baseline_duration_ms": comp.baseline_duration_ms,
        "candidate_duration_ms": comp.candidate_duration_ms,
        "duration_delta_ms": comp.duration_delta_ms,
        "baseline_tool_calls": comp.baseline_tool_calls,
        "candidate_tool_calls": comp.candidate_tool_calls,
        "tool_call_delta": comp.tool_call_delta,
        "tool_sequence_changed": comp.tool_sequence_changed,
        "baseline_tool_sequence": comp.baseline_tool_sequence,
        "candidate_tool_sequence": comp.candidate_tool_sequence,
        "baseline_error_count": comp.baseline_error_count,
        "candidate_error_count": comp.candidate_error_count,
        "error_delta": comp.error_delta,
        "baseline_tokens": comp.baseline_tokens,
        "candidate_tokens": comp.candidate_tokens,
        "token_delta": comp.token_delta,
        "regression_detected": comp.regression_detected,
    }
