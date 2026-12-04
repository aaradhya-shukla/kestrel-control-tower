# Stage 1: frontend. Placeholder page until the React front page lands (step 2).
FROM node:20-slim AS frontend
WORKDIR /frontend
RUN mkdir -p dist && printf '%s\n' \
    '<!doctype html><meta charset="utf-8"><title>Kestrel Control Tower</title>' \
    '<p>Kestrel Control Tower API is running. Front page coming next. See <a href="/docs">/docs</a> and <a href="/health">/health</a>.</p>' \
    > dist/index.html

# Stage 2: backend (FastAPI serves the API and the built frontend).
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.5 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --frozen --no-dev
ENV PATH=/app/.venv/bin:$PATH
# Install DuckDB's sqlite extension now, so startup needs no network.
RUN python -c "import duckdb; duckdb.connect().execute('INSTALL sqlite')"
COPY --from=frontend /frontend/dist /app/frontend/dist
ENV DATA_DIR=/data PACK_PATH=/pack
EXPOSE 8000
CMD ["kestrel", "serve", "--host", "0.0.0.0", "--port", "8000"]
