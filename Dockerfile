FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BURHAN_STORAGE_PATH=/data/memory.json \
    BURHAN_AGENT_ID=remote-default \
    BURHAN_MCP_ALLOW_WRITES=false

WORKDIR /app
COPY . /app

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir . \
    && python -m pip install --no-cache-dir "mcp>=1.2.0,<2.0.0" "uvicorn>=0.27,<1" \
    && python -m pip install --no-cache-dir --no-deps ./integrations/burhan-mcp

EXPOSE 8080
CMD ["sh", "-c", "uvicorn burhan_mcp.remote:app --host 0.0.0.0 --port ${PORT:-8080}"]
