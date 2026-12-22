"""AgentReplay Python SDK.

``AgentReplay`` is the main entry point. Record, replay and evaluate AI agent
executions.

Example::

    from agentreplay import AgentReplay

    replay = AgentReplay(project_name="my-agent", local=True)

    @replay.trace
    def run_agent(task):
        return my_agent.execute(task)

    run_agent("Research the latest AI developments")
"""

from .core import AgentReplay
from .events import (
    AgentEvent,
    ErrorInfo,
    EventType,
    ExecutionRecord,
    SpanContext,
    TokenUsage,
    new_id,
    new_span_id,
    new_trace_id,
    utc_now,
)
from .recorder import Recorder

__version__ = "0.1.0"

__all__ = [
    "AgentEvent",
    "AgentReplay",
    "ErrorInfo",
    "EventType",
    "ExecutionRecord",
    "Recorder",
    "SpanContext",
    "TokenUsage",
    "__version__",
    "new_id",
    "new_span_id",
    "new_trace_id",
    "utc_now",
]
