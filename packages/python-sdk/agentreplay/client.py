"""HTTP client for sending events to the AgentReplay server.

Used when ``local=False`` and a ``server_url`` is configured. Remote failures
are logged (debug) and swallowed so local recording is never blocked by a
remote outage -- local-first operation takes precedence.
"""

from __future__ import annotations

import logging
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover - httpx is optional for remote mode
    httpx = None  # type: ignore[assignment]

_logger = logging.getLogger(__name__)


class _HttpClient:
    def __init__(self, server_url: str | None, api_key: str | None) -> None:
        self.server_url = server_url.rstrip("/") if server_url else ""
        self.api_key = api_key
        self._client: Any = None

    def _get_client(self) -> Any:
        if httpx is None:
            return None
        if self._client is None:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.Client(
                base_url=self.server_url, headers=headers, timeout=5.0
            )
        return self._client

    def send_event(self, event: Any) -> None:
        client = self._get_client()
        if client is None:
            return
        try:
            client.post("/api/v1/events", json=event.model_dump())
        except httpx.HTTPError:
            # Local-first: remote unavailability must never block recording.
            _logger.debug("Remote event ingestion failed; local-first recording continues")

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
