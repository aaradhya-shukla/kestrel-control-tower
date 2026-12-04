"""`kestrel build` and `kestrel ingest freight`."""

import argparse
import sys

from app.core.config import get_settings
from pipeline.build import BuildError, build


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kestrel")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="copy the ops DB and build the DuckDB store")
    ingest = sub.add_parser("ingest", help="ingest an external source")
    ingest.add_argument("source", choices=["freight"])
    args = parser.parse_args(argv)

    settings = get_settings()
    if args.command == "build":
        try:
            result = build(settings.pack_path, settings.data_dir)
        except BuildError as e:
            print(f"kestrel build: {e}", file=sys.stderr)
            return 1
        print(f"built {result.path} ({result.raw_rows:,} raw rows) in {result.seconds:.1f}s")
        return 0

    print(f"kestrel ingest {args.source}: not implemented yet", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
