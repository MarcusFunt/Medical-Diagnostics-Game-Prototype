"""Read-only public dataset catalog. No network access or patient data imports."""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "fixtures/reference/sources-v1.json"


def catalog():
    rows = json.loads(PATH.read_text(encoding="utf-8"))
    fields = {"id", "title", "url", "rights", "availability", "scope", "citation"}
    if (not isinstance(rows, list) or len({r["id"] for r in rows}) != len(rows)
            or any(set(r) != fields or not r["url"].startswith("https://")
                   or r["availability"] not in {"Bundled derivative", "Research reference"} for r in rows)):
        raise ValueError("Invalid reference source catalog")
    return rows
