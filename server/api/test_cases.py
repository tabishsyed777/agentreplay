"""Test-case (regression test) management routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from ..storage import TestCaseStore

router = APIRouter(prefix="/api/v1")

_store: TestCaseStore | None = None


def set_store(store: TestCaseStore) -> None:
    global _store
    _store = store


@router.get("/test-cases")
async def list_test_cases() -> dict[str, Any]:
    if _store is None:
        raise HTTPException(status_code=500, detail="test case store not configured")
    return {"test_cases": _store.list()}


@router.post("/test-cases")
async def create_test_case(case: dict[str, Any]) -> dict[str, Any]:
    if _store is None:
        raise HTTPException(status_code=500, detail="test case store not configured")
    created = _store.create(case)
    return created


@router.delete("/test-cases/{case_id}")
async def delete_test_case(case_id: str) -> dict[str, str]:
    if _store is None:
        raise HTTPException(status_code=500, detail="test case store not configured")
    ok = _store.delete(case_id)
    if not ok:
        raise HTTPException(status_code=404, detail="test case not found")
    return {"status": "deleted"}
