"""
Command line: python -m src fetch | load | serve | mcp   (run from the repo root)

  fetch [--limit N] [--from-raw]       NASA TAP -> data/raw + data/processed CSV, metadata, data dictionary
  load  [--csv PATH] [--batch-size N] [--reset]
                                       processed CSV -> database (upsert by name; --reset drops all tables first)
  serve [--host H] [--port P] [--reload]   REST API (uvicorn)
  mcp                                  MCP server over stdio (normally started by the AI service)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src", description="Exoplanet Atlas")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="Download from NASA and build the cleaned dataset")
    fetch.add_argument("--limit", type=int, default=None, help="Only fetch this many rows (testing)")
    fetch.add_argument("--from-raw", action="store_true", help="Reuse data/raw/exoplanets_raw.csv instead of calling NASA")
    fetch.add_argument("--log-level", default=config.LOG_LEVEL, choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    load = sub.add_parser("load", help="Load the cleaned CSV into the database")
    load.add_argument("--csv", default=str(config.PROCESSED_PLANETS_FILE), help="Cleaned dataset CSV")
    load.add_argument("--batch-size", type=int, default=500, help="Rows per commit")
    load.add_argument("--reset", action="store_true", help="Drop and recreate all tables first")

    serve = sub.add_parser("serve", help="Run the REST API")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.add_argument("--reload", action="store_true")

    sub.add_parser("mcp", help="Run the MCP server over stdio")
    return parser


def cmd_fetch(args: argparse.Namespace) -> int:
    from src.pipeline.service import run_pipeline

    config.configure_logging(args.log_level, log_to_file=True)
    result = run_pipeline(limit=args.limit, use_existing_raw=args.from_raw)
    print(f"Exoplanets processed : {result['output_rows']} (from {result['input_rows']} fetched)")
    print(f"Unique host stars    : {result['unique_host_stars']}")
    print(f"Multi-planet systems : {result['multi_planet_systems']}")
    print(f"Columns              : {result['columns_count']}")
    print(f"Processed CSV        : {result['processed_csv_path']}")
    return 0


def cmd_load(args: argparse.Namespace) -> int:
    from src.database.connection import reset_db
    from src.database.ingestion import ingest_from_csv

    config.configure_logging()
    csv = Path(args.csv)
    if not csv.exists():
        print(f"Source CSV not found: {csv}. Run 'python -m src fetch' first.", file=sys.stderr)
        return 1
    if args.reset:
        reset_db()
    stats = ingest_from_csv(csv_path=csv, batch_size=args.batch_size)
    print(f"Rows processed : {stats['rows_processed']}")
    print(f"Systems        : {stats['systems_count']}")
    print(f"Stars          : {stats['stars_count']}")
    print(f"Planets        : {stats['planets_count']}")
    print(f"Discoveries    : {stats['discoveries_count']}")
    print(f"Elapsed        : {stats['elapsed_seconds']}s")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=args.host or config.settings.HOST,
        port=args.port or config.settings.PORT,
        reload=args.reload or config.settings.DEBUG,
    )
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    from src.ai.mcp.server import run_mcp_server as run_mcp

    run_mcp()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return {"fetch": cmd_fetch, "load": cmd_load, "serve": cmd_serve, "mcp": cmd_mcp}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
