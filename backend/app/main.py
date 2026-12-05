"""FastAPI app. Every response, including errors, carries the as-of date."""

import logging
import time

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import analyses, ask, data_quality, explain, health, metrics
from app.api.strict import reject_unknown_query_params
from app.core.config import REPO_ROOT
from app.core.db import StoreNotReady, current_dates
from app.core.errors import InvalidRequest, OutOfScope
from app.core.logging import setup_logging
from app.llm.client import LLMNotConfigured, LLMUnavailable

setup_logging()
log = logging.getLogger("kestrel.request")

# API paths are logged at INFO and above; the static front end (JS, CSS) only at DEBUG.
API_PREFIXES = ("/health", "/metrics", "/analyses", "/explain", "/ask", "/data-quality")

app = FastAPI(title="Kestrel Control Tower", dependencies=[Depends(reject_unknown_query_params)])
app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(data_quality.router)
app.include_router(analyses.router)
app.include_router(explain.router)
app.include_router(ask.router)


def _level(path: str, status: int, error: str | None) -> int:
    if status >= 500:
        return logging.ERROR
    if error == "out_of_scope":
        return logging.WARNING  # an audit event: someone asked outside their view
    if not path.startswith(API_PREFIXES):
        return logging.DEBUG
    return logging.INFO


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One line per request: method, path (never the query string), status, duration and the
    region scope, the only query value logged (repr, so a crafted value cannot forge a line)."""
    started = time.perf_counter()
    region = request.query_params.get("region")
    scope = repr(region[:40]) if region is not None else "national"
    path = request.url.path
    try:
        response = await call_next(request)
    except Exception:
        ms = (time.perf_counter() - started) * 1000
        log.exception(
            "%s %s status=500 duration_ms=%.1f region=%s", request.method, path, ms, scope
        )
        raise
    ms = (time.perf_counter() - started) * 1000
    error = response.headers.get("x-kestrel-error")
    log.log(
        _level(path, response.status_code, error),
        "%s %s status=%d duration_ms=%.1f region=%s%s",
        request.method, path, response.status_code, ms, scope,
        f" error={error}" if error else "",
    )  # fmt: skip
    return response


def _error(status: int, error: str, message: str) -> JSONResponse:
    # the error code also goes in a header so the request log can tell an out-of-scope 403
    return JSONResponse(
        {
            "error": error,
            "message": message,
            "as_of": (d := current_dates()) and d.as_of.isoformat(),
        },
        status_code=status,
        headers={"x-kestrel-error": error},
    )


@app.exception_handler(InvalidRequest)
def _invalid(_: Request, e: InvalidRequest) -> JSONResponse:
    return _error(400, "invalid_request", str(e))


@app.exception_handler(OutOfScope)
def _out_of_scope(_: Request, e: OutOfScope) -> JSONResponse:
    return _error(403, "out_of_scope", str(e))


@app.exception_handler(StoreNotReady)
def _no_store(_: Request, e: StoreNotReady) -> JSONResponse:
    log.error("no store: %s", e)
    return _error(503, "no_store", str(e))


@app.exception_handler(LLMNotConfigured)
def _no_llm(_: Request, e: LLMNotConfigured) -> JSONResponse:
    return _error(503, "llm_not_configured", str(e))


@app.exception_handler(LLMUnavailable)
def _llm_down(_: Request, e: LLMUnavailable) -> JSONResponse:
    log.error("language model call failed", exc_info=e)
    return _error(502, "llm_unavailable", f"The language model could not answer: {e}")


@app.exception_handler(HTTPException)
def _http(_: Request, e: HTTPException) -> JSONResponse:
    return _error(e.status_code, "not_found" if e.status_code == 404 else "error", str(e.detail))


# The built frontend, served last so API routes win. Absent in dev until `npm run build`.
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
