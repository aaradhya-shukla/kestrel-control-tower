from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import StoreNotReady, connect, store_path
from pipeline.ingest.run_log import last_runs

router = APIRouter(tags=["health"])


def freight_status(partner_api_key: str | None, runs: list[dict]) -> dict:
    """What the freight tile should say. The ingest itself arrives in step 4."""
    if not partner_api_key:
        return {"loaded": False, "message": "freight not loaded: PARTNER_API_KEY not set"}
    freight_runs = [r for r in runs if r["source"] == "freight"]
    if not freight_runs:
        return {"loaded": False, "message": "freight not loaded: ingest not built yet"}
    last = freight_runs[0]
    if last["status"] != "succeeded":
        return {
            "loaded": False,
            "message": f"partner API unreachable, last attempt {last['started_at']}",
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
