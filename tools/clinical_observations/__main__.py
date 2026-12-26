"""Command line entry point for local observation imports."""
import argparse
import csv
import json
import sqlite3
import sys

from .importer import audit_labels, build_database, report_database
from .sources import fetch, snapshot


def main(argv=None):
    parser = argparse.ArgumentParser(description="Import local eICU and VitalDB observations")
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("fetch", help="Download public source files into a cache")
    download.add_argument("dataset", choices=("eicu", "vitaldb"))
    download.add_argument("--cache", required=True)
    monitors = download.add_mutually_exclusive_group()
    monitors.add_argument("--monitor-case-id", action="append", default=[],
                          help="Download a VitalDB native recording; repeat for more cases")
    monitors.add_argument("--all-monitors", action="store_true",
                          help="Download every VitalDB recording, which can require over 100 GB")
    snap = commands.add_parser("snapshot", help="Record an existing local source cache")
    snap.add_argument("dataset", choices=("eicu", "vitaldb"))
    snap.add_argument("--cache", required=True)
    build = commands.add_parser("build", help="Build a local SQLite database")
    build.add_argument("--eicu", help="eICU cache directory")
    build.add_argument("--vitaldb", help="VitalDB cache directory")
    build.add_argument("--output", required=True)
    build.add_argument("--limit-episodes", type=int, help="First N episodes per dataset in source order")
    build.add_argument("--skip-vitals", action="store_true", help="Import labs and labels only")
    build.add_argument("--replace", action="store_true")
    report = commands.add_parser("report", help="Print aggregate import and mapping counts")
    report.add_argument("--database", required=True)
    audit = commands.add_parser("audit", help="Review pathology mapping coverage")
    audit.add_argument("--database", required=True)
    audit.add_argument("--limit", type=int, default=25)
    audit.add_argument("--include-source-text", action="store_true",
                       help="Include local source labels and codes in the output")
    args = parser.parse_args(argv)
    def progress(message):
        print(message, file=sys.stderr, flush=True)
    try:
        if args.command == "fetch":
            result = fetch(args.cache, args.dataset, args.monitor_case_id, args.all_monitors, progress)
        elif args.command == "snapshot":
            result = snapshot(args.cache, args.dataset)
        elif args.command == "build":
            result = {"database": str(build_database(args.output, eicu=args.eicu,
                      vitaldb=args.vitaldb, limit_episodes=args.limit_episodes,
                      skip_vitals=args.skip_vitals, replace=args.replace, progress=progress))}
        elif args.command == "report":
            result = report_database(args.database)
        else:
            result = audit_labels(args.database, limit=args.limit,
                                  include_source_text=args.include_source_text)
        if args.command in ("fetch", "snapshot"):
            result = {"dataset": result["dataset"], "files": len(result["files"]),
                      "acquisition": result["acquisition"], "snapshot_utc": result["snapshot_utc"]}
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError, EOFError, csv.Error, sqlite3.Error) as exc:
        print(f"Import error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
