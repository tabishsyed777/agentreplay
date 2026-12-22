"""Deterministic replay route."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from replay_engine import DeterministicReplayEngine

router = APIRouter(prefix="/api/v1")

_sdk: Any = None


def set_sdk(sdk: Any) -> None:
    global _sdk
    _sdk = sdk


@router.post("/replay/{execution_id}")
async def replay_execution(execution_id: str) -> dict[str, Any]:
    engine = DeterministicReplayEngine(_sdk)
    result = engine.replay(execution_id)
    if result.status == "not_found":
        raise HTTPException(status_code=404, detail="execution not found")
    return {
        "execution_id": result.execution_id,
        "mode": result.mode,
        "status": result.status,
        "external_operations_executed": result.external_operations_executed,
        "tool_call_count": result.tool_call_count,
        "error_count": result.error_count,
        "total_duration_ms": result.total_duration_ms,
        "steps": [
            {
                "step": s.step,
                "event_type": s.event_type,
                "tool_name": s.tool_name,
                "model_id": s.model_id,
                "input": s.input,
                "output": s.output,
                "error": s.error,
                "duration_ms": s.duration_ms,
                "timestamp": s.timestamp,
            }
            for s in result.steps
        ],
        "summary": result.summary,
    }
