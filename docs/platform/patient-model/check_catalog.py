"""Check the Stage 1 design catalog. This does not validate clinical mappings."""

import argparse
import copy
import json
import re
import sys
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_SCHEMA = HERE.parents[2] / "contracts" / "platform-v1.schema.json"
CATALOG = HERE / "02-variable-catalog.json"
DESIGN_UNITS = {"ug/L"}
ID = re.compile(r"[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*")


def validate_catalog(catalog, v1_units):
    """Raise ValueError for structural errors in the proposed design."""
    for key in ("catalog_version", "scope"):
        if not isinstance(catalog.get(key), str) or not catalog[key].strip():
            raise ValueError(f"Missing {key}")
    owners = catalog.get("owners")
    if not isinstance(owners, list) or not owners or any(
        not isinstance(owner, str) or not owner for owner in owners
    ) or len(owners) != len(set(owners)):
        raise ValueError("Invalid or duplicate owners")
    entries = catalog.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Missing entries")
    by_id = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Entry must be an object")
        key = entry.get("id")
        if not isinstance(key, str) or ID.fullmatch(key) is None or key in by_id:
            raise ValueError(f"Invalid or duplicate ID {key!r}")
        if entry.get("kind") not in {"state", "observation", "finding"}:
            raise ValueError(f"Invalid kind for {key}")
        if entry.get("owner") not in owners:
            raise ValueError(f"Unknown owner for {key}")
        if "unit" not in entry:
            raise ValueError(f"Missing unit field for {key}")
        unit = entry["unit"]
        if unit is not None and (not isinstance(unit, str) or unit not in v1_units | DESIGN_UNITS):
            raise ValueError(f"Unknown design unit for {key}: {unit!r}")
        if entry["kind"] == "observation" and unit is None:
            raise ValueError(f"Missing numerical observation unit for {key}")
        if not isinstance(entry.get("meaning"), str) or not entry["meaning"].strip():
            raise ValueError(f"Missing meaning for {key}")
        value_type = entry.get("value_type")
        if value_type == "number":
            if unit is None or "values" in entry:
                raise ValueError(f"Invalid numerical representation for {key}")
        elif value_type == "category":
            values = entry.get("values")
            if unit is not None or not isinstance(values, list) or not values or any(
                not isinstance(value, str) or not value for value in values
            ) or len(values) != len(set(values)):
                raise ValueError(f"Invalid category vocabulary for {key}")
        else:
            raise ValueError(f"Invalid value type for {key}")
        if not isinstance(entry.get("current_source"), str) or not entry["current_source"].strip():
            raise ValueError(f"Missing current source for {key}")
        candidate = entry.get("candidate_provider")
        if candidate is not None and not isinstance(candidate, str):
            raise ValueError(f"Invalid candidate provider for {key}")
        inputs = entry.get("inputs")
        if not isinstance(inputs, list) or any(not isinstance(item, str) for item in inputs):
            raise ValueError(f"Invalid inputs for {key}")
        if len(inputs) != len(set(inputs)):
            raise ValueError(f"Duplicate input for {key}")
        by_id[key] = entry

    visited, visiting = set(), set()

    def visit(key):
        if key not in by_id:
            raise ValueError(f"Unresolved input {key}")
        if key in visiting:
            raise ValueError(f"Dependency cycle at {key}")
        if key in visited:
            return
        visiting.add(key)
        for dependency in by_id[key]["inputs"]:
            visit(dependency)
        visiting.remove(key)
        visited.add(key)

    for key in by_id:
        visit(key)
    return {entry["unit"] for entry in entries if entry["unit"] is not None} - v1_units


def self_test(catalog, units):
    class CatalogTests(unittest.TestCase):
        def test_valid(self):
            validate_catalog(catalog, units)

        def test_duplicate_id(self):
            changed = copy.deepcopy(catalog)
            changed["entries"].append(copy.deepcopy(changed["entries"][0]))
            with self.assertRaisesRegex(ValueError, "duplicate ID"):
                validate_catalog(changed, units)

        def test_unknown_owner(self):
            changed = copy.deepcopy(catalog)
            changed["entries"][0]["owner"] = "missing-owner"
            with self.assertRaisesRegex(ValueError, "Unknown owner"):
                validate_catalog(changed, units)

        def test_missing_input(self):
            changed = copy.deepcopy(catalog)
            changed["entries"][0]["inputs"] = ["state.missing"]
            with self.assertRaisesRegex(ValueError, "Unresolved input"):
                validate_catalog(changed, units)

        def test_cycle(self):
            changed = copy.deepcopy(catalog)
            first = changed["entries"][0]
            first["inputs"] = [first["id"]]
            with self.assertRaisesRegex(ValueError, "Dependency cycle"):
                validate_catalog(changed, units)

        def test_unknown_unit(self):
            changed = copy.deepcopy(catalog)
            changed["entries"][0]["unit"] = "unmapped-unit"
            with self.assertRaisesRegex(ValueError, "Unknown design unit"):
                validate_catalog(changed, units)

        def test_missing_meaning(self):
            changed = copy.deepcopy(catalog)
            changed["entries"][0]["meaning"] = ""
            with self.assertRaisesRegex(ValueError, "Missing meaning"):
                validate_catalog(changed, units)

        def test_empty_vocabulary(self):
            changed = copy.deepcopy(catalog)
            changed["entries"][0]["values"] = []
            with self.assertRaisesRegex(ValueError, "Invalid category vocabulary"):
                validate_catalog(changed, units)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CatalogTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    schema = json.loads(args.schema.read_text(encoding="utf-8"))
    units = set(schema["$defs"]["Unit"]["enum"])
    extensions = validate_catalog(catalog, units)
    print(f"Validated {len(catalog['entries'])} design entries and {len(catalog['owners'])} owners")
    print("Units requiring a v1 compatibility decision:", ", ".join(sorted(extensions)) or "none")
    return 0 if not args.self_test or self_test(catalog, units) else 1


if __name__ == "__main__":
    sys.exit(main())
