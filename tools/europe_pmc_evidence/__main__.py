"""Command-line entry point for the Europe PMC research importer."""
import argparse
import json
from pathlib import Path
import sys
from urllib.error import URLError

from . import core


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect and verify open Europe PMC case-report evidence")
    parser.add_argument("--cache", default=".local/europe-pmc", help="Local source cache directory")
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="Find candidate case reports")
    search.add_argument("topic")
    search.add_argument("--limit", type=int, default=20)
    fetch = commands.add_parser("fetch", help="Fetch and verify one openly licensed article")
    fetch.add_argument("pmcid")
    inspect = commands.add_parser("inspect", help="Verify and show the cached provenance manifest")
    inspect.add_argument("pmcid")
    verify = commands.add_parser("verify", help="Verify a local evidence-reference record")
    verify.add_argument("record", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "search":
            result = core.search(args.topic, args.limit)
        elif args.command == "fetch":
            result = core.fetch(args.pmcid, args.cache)
        elif args.command == "inspect":
            result = core.verify_cache(args.pmcid, args.cache)
        else:
            result = core.verify_record(json.loads(args.record.read_text(encoding="utf-8")), args.cache)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if result.get("failures") else 0
    except (OSError, ValueError, RuntimeError, URLError) as exc:
        print(f"Evidence import error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
