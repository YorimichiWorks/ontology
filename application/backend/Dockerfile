FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.13-slim AS builder
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN UV_PYTHON_DOWNLOADS=never uv sync --locked --no-dev --compile-bytecode

FROM python:3.13-slim
WORKDIR /app
RUN useradd --system --create-home --uid 10001 app
COPY --from=builder /app/.venv /app/.venv
COPY src ./src
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1
USER app
CMD ["python", "-m", "app.main"]
