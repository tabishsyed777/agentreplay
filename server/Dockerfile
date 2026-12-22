FROM python:3.12-slim

WORKDIR /app

# Install AgentReplay packages from the monorepo.
COPY packages/python-sdk ./packages/python-sdk
COPY packages/replay-engine ./packages/replay-engine
RUN pip install --no-cache-dir \
    ./packages/python-sdk[remote] \
    ./packages/replay-engine \
    fastapi uvicorn httpx

COPY server ./server

ENV AGENTREPLAY_STORAGE_DIR=/data
EXPOSE 8000

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8000"]
