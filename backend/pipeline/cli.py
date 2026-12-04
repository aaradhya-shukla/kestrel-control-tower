"""`kestrel build` and `kestrel ingest freight`. Commands are filled in during Step 1 and Step 4."""

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kestrel")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="copy the ops DB and build the DuckDB store")
    ingest = sub.add_parser("ingest", help="ingest an external source")
    ingest.add_argument("source", choices=["freight"])
    args = parser.parse_args(argv)

    print(f"kestrel {args.command}: not implemented yet", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
