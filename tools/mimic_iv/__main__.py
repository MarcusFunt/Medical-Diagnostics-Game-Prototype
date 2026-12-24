"""Command-line entry point. Run from the repository root."""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

from .importer import build_database, cohort_summary, fetch_demo, report_database
from .arterial import arterial_panel_audit
from .paired import paired_panel_audit
from .serial import serial_panel_audit


def main(argv=None):
    parser = argparse.ArgumentParser(description="Import the public MIMIC-IV 2.2 demo")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="Download and verify the pinned public files")
    fetch.add_argument("--cache", required=True, help="Local directory for the original files")
    build = commands.add_parser("build", help="Build a local SQLite database from verified files")
    build.add_argument("--source", required=True, help="Directory created by fetch")
    build.add_argument("--output", required=True, help="Destination SQLite file")
    build.add_argument("--replace", action="store_true", help="Replace an existing output on success")
    report = commands.add_parser("report", help="Print aggregate import counts")
    report.add_argument("--database", required=True)
    cohort = commands.add_parser("cohort", help="Summarize one lab in a coded admission cohort")
    cohort.add_argument("--database", required=True)
    cohort.add_argument("--code", required=True, help="ICD code, with or without a decimal point")
    cohort.add_argument("--version", type=int, choices=(9, 10), required=True)
    cohort.add_argument("--item-id", type=int, required=True, help="MIMIC lab item ID")
    cohort.add_argument("--hours", type=int, default=24, help="Window after hospital admission")
    arterial = commands.add_parser("arterial-audit", help="Aggregate strict paired arterial blood-gas coverage")
    arterial.add_argument("--database", required=True)
    arterial.add_argument("--prefix", action="append", required=True, metavar="VERSION:CODE",
                          help="Repeat an ICD prefix, e.g. 9:486 or 10:J18")
    arterial.add_argument("--hours", type=int, default=24, help="Window after hospital admission, 1–168 h")
    paired = commands.add_parser("paired-audit", help="Aggregate strict paired CBC or chemistry coverage")
    paired.add_argument("--database", required=True)
    paired.add_argument("--panel", choices=("cbc", "chemistry"), required=True)
    paired.add_argument("--prefix", action="append", default=[], metavar="VERSION:CODE",
                        help="Optional repeated ICD prefixes; default all linked admissions")
    paired.add_argument("--hours", type=int, default=24, help="Window after hospital admission, 1-168 h")
    paired.add_argument("--output", type=Path, help="New aggregate JSON path; never overwrites")
    serial = commands.add_parser("serial-audit", help="Aggregate strict two-draw same-admission coverage")
    serial.add_argument("--database", required=True)
    serial.add_argument("--panel", choices=("cbc", "chemistry"), required=True)
    serial.add_argument("--prefix", action="append", default=[], metavar="VERSION:CODE")
    serial.add_argument("--baseline-hours", type=int, default=24)
    serial.add_argument("--min-gap-hours", type=int, default=6)
    serial.add_argument("--max-gap-hours", type=int, default=24)
    serial.add_argument("--output", type=Path, help="New aggregate JSON path; never overwrites")
    args = parser.parse_args(argv)
    def progress(message):
        print(message, file=sys.stderr, flush=True)

    try:
        if args.command == "fetch":
            result = {"cache": str(fetch_demo(args.cache, progress=progress)), "status": "verified"}
        elif args.command == "build":
            result = {"database": str(build_database(args.source, args.output,
                      replace=args.replace, progress=progress))}
        elif args.command == "report":
            result = report_database(args.database)
        elif args.command == "cohort":
            result = cohort_summary(args.database, args.code, args.version, args.item_id, args.hours)
        else:
            prefixes = []
            for value in args.prefix:
                version, separator, code = value.partition(":")
                if not separator or version not in ("9", "10"):
                    raise ValueError("Invalid ICD prefix; use VERSION:CODE")
                prefixes.append((int(version), code))
            if args.command == "arterial-audit":
                result = arterial_panel_audit(args.database, prefixes, hours=args.hours)
            elif args.command == "paired-audit":
                result = paired_panel_audit(args.database, args.panel, prefixes, hours=args.hours)
            else:
                result = serial_panel_audit(args.database, args.panel, prefixes, baseline_hours=args.baseline_hours,
                                            min_gap_hours=args.min_gap_hours,max_gap_hours=args.max_gap_hours)
            if args.command in ("paired-audit", "serial-audit") and args.output is not None:
                with args.output.open("x", encoding="utf-8") as file:
                    json.dump(result, file, indent=2, ensure_ascii=False, allow_nan=False)
                    file.write("\n")
                result = {"output": str(args.output), "status": "written"}
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return 0
    except (OSError, ValueError, EOFError, csv.Error, sqlite3.Error) as exc:
        print(f"Import error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
