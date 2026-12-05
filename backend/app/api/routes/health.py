from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import StoreNotReady, connect, store_path
from pipeline.ingest.run_log import last_runs

router = APIRouter(tags=["health"])

# What is missing and how to fix it; never the key itself.
NO_KEY_MESSAGE = (
    "freight not loaded: PARTNER_API_KEY not set. The mock key ships with the assignment pack "
    '(README, "Partner API key", says where). Add PARTNER_API_KEY=… to .env and restart with '
    "`docker compose up -d` or `make dev`."
)


def freight_status(partner_api_key: str | None, runs: list[dict]) -> dict:
    """What the freight tile should say, from the freight runs in the run log."""
    if not partner_api_key:
        return {"loaded": False, "reason": "no_key", "message": NO_KEY_MESSAGE}
    freight_runs = [r for r in runs if r["source"] == "freight"]
    done = next((r for r in freight_runs if r["status"] == "succeeded"), None)
    if not freight_runs:
        return {"loaded": False, "message": "freight not loaded: no ingest has run yet"}
    last = freight_runs[0]
    if last["status"] == "running":
        if done:
            return {"loaded": True, "message": f"loaded {done['finished_at']}; refreshing"}
        return {"loaded": False, "message": "first load in progress"}
    if last["status"] != "succeeded":
        reason = (
            "partner API rejected PARTNER_API_KEY"
            if "rejected PARTNER_API_KEY" in (last["error"] or "")
            else "partner API unreachable"
        )
        stale = f"; showing the load from {done['finished_at']}" if done else ""
        return {
            "loaded": done is not None,
            "message": f"{reason}, last attempt {last['started_at']}{stale}",
        }
    return {"loaded": True, "message": f"loaded {last['finished_at']}", "rows": last["rows"]}


@router.get("/health")
def health():
    settings = get_settings()
    runs = last_runs(settings.data_dir)
    body = {
        "as_of": None,
        "ingest_runs": runs,
        "freight": freight_status(settings.partner_api_key, runs),
        "ask": {"llm_configured": settings.anthropic_api_key is not None},
    }
    try:
        store = store_path().name
        con = connect()
    except StoreNotReady as e:
        return JSONResponse({"status": "no_store", "message": str(e), **body}, status_code=503)
    try:
        built, seconds, raw_rows, as_of, data_start, dates_source = con.execute(
            "SELECT built_at, build_seconds, raw_rows, as_of, data_start, dates_source "
            "FROM build_info"
        ).fetchone()
        orders, dispatches, returns = con.execute(
            "SELECT (SELECT max(order_date) FROM clean.orders), "
            "(SELECT max(dispatch_date) FROM clean.deliveries), "
            "(SELECT max(return_date) FROM clean.returns)"
        ).fetchone()
    finally:
        con.close()
    return {
        "status": "ok",
        "store": store,
        "data_built_at": built.isoformat(),
        "build_seconds": round(seconds, 2),
        "raw_rows": raw_rows,
        "data_through": {
            "orders": orders and orders.isoformat(),
            "dispatches": dispatches and dispatches.isoformat(),
            "returns": returns and returns.isoformat(),
        },
        **body,
        "as_of": as_of.isoformat(),
        "data_window": {
            "as_of": as_of.isoformat(),
            "data_start": data_start.isoformat(),
            "source": dates_source,
        },
    }
