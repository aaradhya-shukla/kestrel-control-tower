# Stage 1: frontend. Vite build of the front page; only dist/ is copied into the final image.
FROM node:20-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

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
COPY --from=frontend /frontend/dist /app/frontend/dist
# Recorded ask-anything transcripts (make evals), shown on the ask screen when no key is set.
COPY docs/transcripts /app/docs/transcripts
ENV DATA_DIR=/data PACK_PATH=/pack
EXPOSE 8000
CMD ["kestrel", "serve", "--host", "0.0.0.0", "--port", "8000"]
