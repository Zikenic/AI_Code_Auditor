FROM python:3.12.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends git curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock alembic.ini README.md ./
COPY src ./src
COPY ["Project Documents/prompts", "./Project Documents/prompts"]

RUN uv sync --frozen --extra dev \
    && useradd --create-home --uid 10001 auditor \
    && mkdir -p /data \
    && chown -R auditor:auditor /app /data

ENV PYTHONPATH=/app/src
ENV DATABASE_URL=sqlite:////data/auditor.db

USER auditor

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync uvicorn auditor.api.app:create_app --factory --host 0.0.0.0 --port 8000"]
