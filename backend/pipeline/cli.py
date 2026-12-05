"""`kestrel build`, `kestrel serve` and `kestrel ingest freight`."""

import argparse
import os
import sys
import threading

from app.core.config import get_settings
from app.core.logging import setup_logging
from pipeline.build import BuildError, build, rebuild
from pipeline.ingest.freight import ingest_freight
from pipeline.ingest.freight_client import FreightClient, FreightError


def _build() -> bool:
    settings = get_settings()
    try:
        result = build(
            settings.pack_path, settings.data_dir, shown_as=os.environ.get("PACK_PATH_HOST")
        )
    except BuildError as e:
        print(f"kestrel: {e}", file=sys.stderr)
        return False
    except Exception as e:  # anything else: one line, details are in the run log
        first_line = str(e).strip().splitlines()[0] if str(e).strip() else ""
        print(f"kestrel: build failed: {type(e).__name__}: {first_line}", file=sys.stderr)
        return False
    print(
        f"built {result.path} ({result.raw_rows:,} raw rows) in {result.seconds:.1f}s", flush=True
    )
    return True


def ingest_and_rebuild(client: FreightClient | None = None) -> bool:
    """Ingest freight, then rebuild the store so the running API sees the invoices (the store is
    versioned, so no restart). One line of output either way; details are in the run log."""
    settings = get_settings()
    if not settings.partner_api_key:
        print("kestrel: freight not loaded: PARTNER_API_KEY not set", file=sys.stderr)
        return False
    client = client or FreightClient(settings.partner_api_url, settings.partner_api_key)
    try:
        result = ingest_freight(settings.data_dir, client)
        built = rebuild(settings.data_dir)
    except (FreightError, BuildError) as e:
        print(f"kestrel: freight ingest failed: {e}", file=sys.stderr)
        return False
    except Exception as e:  # noqa: BLE001 - one line, details in the run log
        print(f"kestrel: freight ingest failed: {type(e).__name__}: {e}", file=sys.stderr)
        return False
    print(
        f"freight: {result.invoices:,} invoices in {result.pages} pages"
        f"{' (resumed)' if result.resumed_from else ''}, {result.total:,} held; "
        f"{result.requests} requests, retries {result.retries} waiting "
        f"{result.waited_seconds:.0f}s; store rebuilt in {built.seconds:.1f}s",
        flush=True,
    )
    return True


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    parser = argparse.ArgumentParser(prog="kestrel")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="copy the ops DB and build the DuckDB store")
    serve = sub.add_parser("serve", help="build (blocking), then serve the API on :8000")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true")
    ingest = sub.add_parser("ingest", help="ingest an external source")
    ingest.add_argument("source", choices=["freight"])
    args = parser.parse_args(argv)

    if args.command == "build":
        return 0 if _build() else 1

    if args.command == "serve":
        if not _build():
            return 1
        if get_settings().partner_api_key:
            # freight is background work: the API opens now, the tile says "first load in progress"
            threading.Thread(target=ingest_and_rebuild, name="freight", daemon=True).start()
        import uvicorn

        uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)
        return 0

    return 0 if ingest_and_rebuild() else 1


if __name__ == "__main__":
    sys.exit(main())
