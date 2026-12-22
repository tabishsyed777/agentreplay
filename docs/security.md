# Security & Privacy

AgentReplay may record sensitive information (prompts, tool inputs/outputs,
error traces). Treat all recorded execution data as potentially confidential.

## Local-first by default

The Python SDK stores executions on disk (SQLite) under
`~/.agentreplay/storage` unless you explicitly configure a remote server URL.
No data leaves your machine unless you set `server_url` and opt in.

## Redaction of secrets

The recorder redacts common secret-like fields (API keys, tokens, passwords,
credentials) by default. You can configure additional sensitive-field filtering
through the SDK so secrets never reach storage.

## Never log sensitive data by default

Prompts and outputs are recorded only when the developer explicitly chooses to
capture them. Avoid recording sensitive prompts and outputs without user
consent.

## Deterministic replay is safe

Recorded tool calls are **never** re-executed against real external systems
during deterministic replay. Destructive or financial actions are never
repeated without explicit authorization.

## No telemetry

AgentReplay does not collect or send usage telemetry.

## Storage & access

- Encryption at rest is the operator's responsibility (e.g. encrypted
  filesystem/volume).
- Hosted deployments must add authentication and authorization.
- Configurable retention and deletion policies let you purge old executions.
- Each execution can be deleted individually via the SDK or API.

Never expose API keys in dashboard logs or reports.
