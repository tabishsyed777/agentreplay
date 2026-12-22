"""Command-line interface for AgentReplay.

Usage::

    agentreplay dashboard    # start the FastAPI server
    agentreplay export       # export execution traces to JSON
"""

from __future__ import annotations

import json
import os
from typing import Any

import typer

from .recorder import Recorder

app = typer.Typer(help="AgentReplay: flight recorder for AI agents.")


@app.command()
def dashboard(
    storage_dir: str | None = typer.Option(
        None, "--storage-dir", help="Local storage directory."
    ),
    host: str = "127.0.0.1",
    port: int = 8000,
) -> None:
    """Start the AgentReplay API server."""
    if storage_dir:
        os.environ["AGENTREPLAY_STORAGE_DIR"] = storage_dir
    import uvicorn

    uvicorn.run("server.main:app", host=host, port=port, reload=False)


@app.command()
def export(
    execution_id: str | None = typer.Argument(
        None, help="Execution ID to export (omits = all)."
    ),
    storage_dir: str | None = typer.Option(
        None, "--storage-dir", help="Local storage directory."
    ),
    output: str | None = typer.Option(
        None, "--output", "-o", help="Output file (defaults to stdout)."
    ),
) -> None:
    """Export execution trace(s) to JSON."""
    recorder = Recorder(storage_dir=storage_dir)
    if execution_id:
        record = recorder.get_execution(execution_id)
        if record is None:
            typer.secho(f"execution not found: {execution_id}", fg=typer.colors.RED)
            raise typer.Exit(1)
        data: Any = record.model_dump()
    else:
        records = recorder.list_executions(limit=10000)
        data = [r.model_dump() for r in records]
    payload = json.dumps(data, indent=2, default=str)
    if output:
        with open(output, "w") as f:
            f.write(payload)
        typer.secho(f"exported to {output}", fg=typer.colors.GREEN)
    else:
        print(payload)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
