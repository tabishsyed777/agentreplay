"""AgentReplay FastAPI server.

Local-first by default: events are stored in a SQLite database on disk via the
AgentReplay SDK recorder.
"""

from __future__ import annotations

import os

from agentreplay import AgentReplay
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import comparison, executions
from .api import evaluation as evaluation_api
from .api import events as events_api
from .api import replay as replay_api
from .api import test_cases as test_cases_api
from .storage import TestCaseStore, get_recorder

app = FastAPI(title="AgentReplay", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE_DIR = os.environ.get("AGENTREPLAY_STORAGE_DIR")
recorder = get_recorder(STORAGE_DIR)
store = TestCaseStore(STORAGE_DIR)
sdk = AgentReplay(project_name="default", local=True, storage_dir=STORAGE_DIR)

# Share the sdk and store with the API modules.
events_api.set_sdk(sdk)
executions.set_sdk(sdk)
replay_api.set_sdk(sdk)
comparison.set_sdk(sdk)
test_cases_api.set_store(store)
evaluation_api.set_sdk(sdk)
evaluation_api.set_store(store)

app.include_router(events_api.router)
app.include_router(executions.router)
app.include_router(replay_api.router)
app.include_router(comparison.router)
app.include_router(test_cases_api.router)
app.include_router(evaluation_api.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
