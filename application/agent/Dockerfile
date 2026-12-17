FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca_bundle \
    if [ -f /run/secrets/ca_bundle ]; then export SSL_CERT_FILE=/run/secrets/ca_bundle; fi && \
    uv sync --frozen --no-dev --no-cache
COPY --chown=65532:65532 src ./src
ENV PYTHONPATH=/app/src
USER 65532:65532
CMD [".venv/bin/uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]
