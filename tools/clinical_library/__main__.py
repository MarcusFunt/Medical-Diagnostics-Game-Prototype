"""Inspect versioned literature records without loading the game runtime."""
import argparse
import json
import sys

from .core import get_record, load_library, normalize_observation, verify_sources


def main(argv=None):
    parser = argparse.ArgumentParser(description="Inspect the clinical literature library")
    parser.add_argument("--version", default="1")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--tag")
    show = commands.add_parser("show")
    show.add_argument("id")
    show.add_argument("--canonical", action="store_true", help="Include separate normalized numeric views")
    validate = commands.add_parser("validate")
    validate.add_argument("--primary-cache", metavar="CACHE", help="Also check quotes against a Europe PMC source cache")
    args = parser.parse_args(argv)
    try:
        if args.command == "list":
            result = [{"id": r["id"], "title": r["title"], "tags": r["tags"], "review": r["review"]}
                      for r in load_library(args.version) if not args.tag or args.tag in r["tags"]]
        elif args.command == "show":
            result = get_record(args.id, args.version)
            if args.canonical:
                result["canonical_observations"] = {
                    f["id"]: normalize_observation(f) for f in result["facts"] if f["kind"] in {"lab", "vital"}
                }
        else:
            records = load_library(args.version)
            result = {"version": args.version, "records": len(records), "source_checks": None}
            if args.primary_cache:
                result["source_checks"] = verify_sources(args.version, args.primary_cache)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print(f"Clinical library error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
