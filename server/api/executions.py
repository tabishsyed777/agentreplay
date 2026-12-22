"""Execution listing and detail routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(prefix="/api/v1")

_sdk: Any = None


def set_sdk(sdk: Any) -> None:
    global _sdk
    _sdk = sdk


@router.get("/executions")
async def list_executions(
    agent_id: str | None = Query(None),
    project_name: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    records = _sdk.recorder.list_executions(
        agent_id=agent_id,
        project_name=project_name,
        status=status,
        limit=limit,
        offset=offset,
    )
    return {
        "count": len(records),
        "executions": [
            {
                "execution_id": r.execution_id,
                "agent_id": r.agent_id,
                "project_name": r.project_name,
                "started_at": r.started_at.isoformat(),
                "ended_at": r.ended_at.isoformat() if r.ended_at else None,
                "status": r.status,
                "event_count": r.event_count,
            }
            for r in records
        ],
    }


@router.get("/executions/{execution_id}")
async def get_execution(execution_id: str) -> dict[str, Any]:
    record = _sdk.recorder.get_execution(execution_id)
    if record is None:
        raise HTTPException(status_code=404, detail="execution not found")
    return {
        "execution_id": record.execution_id,
        "agent_id": record.agent_id,
        "project_name": record.project_name,
        "started_at": record.started_at.isoformat(),
        "ended_at": record.ended_at.isoformat() if record.ended_at else None,
        "status": record.status,
        "total_duration_ms": record.total_duration_ms,
        "event_count": record.event_count,
        "error": record.error,
        "events": [e.model_dump() for e in record.events],
    }


@router.delete("/executions/{execution_id}")
async def delete_execution(execution_id: str) -> dict[str, str]:
    ok = _sdk.recorder.delete_execution(execution_id)
    if not ok:
        raise HTTPException(status_code=404, detail="execution not found")
    return {"status": "deleted"}
