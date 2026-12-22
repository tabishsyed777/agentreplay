"""Storage backend for the AgentReplay server.

Local-first: uses the SDK's SQLite recorder. A PostgreSQL backend can be
added later by implementing the same ``get_execution``/``list_executions``/
``record_event`` interface.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any, cast

from agentreplay.recorder import Recorder


def get_recorder(storage_dir: str | None = None) -> Recorder:
    if storage_dir is None:
        storage_dir = os.environ.get("AGENTREPLAY_STORAGE_DIR")
    if storage_dir is None:
        storage_dir = str(Path.home() / ".agentreplay" / "storage")
    Path(storage_dir).mkdir(parents=True, exist_ok=True)
    return Recorder(storage_dir=storage_dir)


class TestCaseStore:
    """File-based store for regression test cases.

    Test cases are persisted as individual JSON files under
    ``<storage_dir>/test_cases/``. Local-first: no database migration required.
    """

    def __init__(self, storage_dir: str | None = None) -> None:
        if storage_dir is None:
            storage_dir = os.environ.get("AGENTREPLAY_STORAGE_DIR")
        if storage_dir is None:
            storage_dir = str(Path.home() / ".agentreplay" / "storage")
        self.dir = Path(storage_dir) / "test_cases"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, case_id: str) -> Path:
        return self.dir / f"{case_id}.json"

    def list(self) -> list[dict[str, Any]]:
        cases = []
        for path in sorted(self.dir.glob("*.json")):
            try:
                cases.append(json.loads(path.read_text()))
            except (OSError, json.JSONDecodeError):
                continue
        cases.sort(key=lambda c: c.get("name", ""))
        return cases

    def get(self, case_id: str) -> dict[str, Any] | None:
        path = self._path(case_id)
        if not path.exists():
            return None
        return cast(dict[str, Any], json.loads(path.read_text()))

    def create(self, case: dict[str, Any]) -> dict[str, Any]:
        case_id = case.get("id") or uuid.uuid4().hex
        case = dict(case)
        case["id"] = case_id
        self._path(case_id).write_text(json.dumps(case, indent=2))
        return case

    def delete(self, case_id: str) -> bool:
        path = self._path(case_id)
        if not path.exists():
            return False
        path.unlink()
        return True

