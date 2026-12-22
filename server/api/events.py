"""Event ingestion and retrieval routes."""

from __future__ import annotations

from typing import Any

from agentreplay import AgentEvent
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1")

_sdk: Any = None


def set_sdk(sdk: Any) -> None:
    global _sdk
    _sdk = sdk


@router.post("/events")
async def ingest_event(event: AgentEvent) -> dict[str, Any]:
    try:
        _sdk.recorder.record_event(event)
        return {"status": "recorded", "event_id": event.event_id}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/events")
async def list_events(
    execution_id: str = Query(..., description="Execution identifier"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    record = _sdk.recorder.get_execution(execution_id)
    if record is None:
        raise HTTPException(status_code=404, detail="execution not found")
    events = record.events[offset : offset + limit]
    return {
        "execution_id": execution_id,
        "count": len(record.events),
        "returned": len(events),
        "events": [e.model_dump() for e in events],
    }


class EventListResponse(BaseModel):
    execution_id: str
    count: int
    events: list[AgentEvent]
