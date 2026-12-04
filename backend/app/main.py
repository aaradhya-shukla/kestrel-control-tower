"""FastAPI app. Every response, including errors, carries the as-of date."""

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import data_quality, health, metrics
from app.core.config import REPO_ROOT
from app.core.db import StoreNotReady
from app.core.errors import InvalidRequest, OutOfScope
from app.core.periods import AS_OF

app = FastAPI(title="Kestrel Control Tower")
app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(data_quality.router)


def _error(status: int, error: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"error": error, "message": message, "as_of": AS_OF.isoformat()}, status_code=status
    )


@app.exception_handler(InvalidRequest)
def _invalid(_: Request, e: InvalidRequest) -> JSONResponse:
    return _error(400, "invalid_request", str(e))


@app.exception_handler(OutOfScope)
def _out_of_scope(_: Request, e: OutOfScope) -> JSONResponse:
    return _error(403, "out_of_scope", str(e))


@app.exception_handler(StoreNotReady)
def _no_store(_: Request, e: StoreNotReady) -> JSONResponse:
    return _error(503, "no_store", str(e))


@app.exception_handler(HTTPException)
def _http(_: Request, e: HTTPException) -> JSONResponse:
    return _error(e.status_code, "not_found" if e.status_code == 404 else "error", str(e.detail))


# The built frontend, served last so API routes win. Absent in dev until `npm run build`.
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
