"""`kestrel build`, `kestrel serve` and `kestrel ingest freight`."""

import argparse
import os
import sys

from app.core.config import get_settings
from pipeline.build import BuildError, build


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


def main(argv: list[str] | None = None) -> int:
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
        import uvicorn

        uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)
        return 0

    print(f"kestrel ingest {args.source}: not implemented yet", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
