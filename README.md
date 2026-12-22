# AgentReplay

Flight Recorder, Observability and Regression Testing for AI Agents.

> "Every AI agent execution should be observable, reproducible and testable."

AgentReplay is an open-source developer platform that records, analyzes, replays
and evaluates AI agent executions. It is **not** an AI chat interface — it is
developer infrastructure for autonomous agents.

## Quick start

```bash
pip install agentreplay
```

```python
from agentreplay import AgentReplay

replay = AgentReplay(project_name="my-agent", local=True)

@replay.trace
def run_agent(task):
    result = my_agent.execute(task)
    return result

run_agent("Research the latest AI developments")
```

Then open the dashboard:

```bash
agentreplay dashboard
```

## Repository structure

```
agentreplay/
├── packages/
│   ├── python-sdk/          # AgentReplay Python SDK
│   ├── replay-engine/       # recorder, replay, comparison, evaluator
│   └── integrations/        # openai, langgraph, mcp, generic
├── apps/
│   └── dashboard/           # Next.js dashboard
├── server/                  # FastAPI backend
├── examples/
├── tests/
├── docs/
├── docker-compose.yml
└── README.md
```

## Development phases

1. Event schema & execution recorder
2. Python SDK
3. Local storage & trace retrieval
4. Execution timeline
5. Deterministic replay
6. Evaluation & regression testing
7. Version comparisons
8. Dashboard
9. Framework integrations
10. Testing, docs & release

## Security & privacy

- Local-first operation by default.
- Redaction of API keys and credentials.
- No execution of recorded tool calls during deterministic replay.
- No unnecessary telemetry.

See `docs/security.md` for details.

## License

MIT