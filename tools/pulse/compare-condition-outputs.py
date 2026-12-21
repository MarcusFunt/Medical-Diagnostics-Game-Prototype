"""Print pinned Pulse engineering measurements at a fixed model time."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/gate-a")]
from pulse_adapter import NativePulseRuntime, STEP_MS, MAX_WAIT_MS
from pulse_conditions import catalog
from pulse_laboratory import read_native


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", type=Path, required=True)
    parser.add_argument("--at-ms", type=int, default=30000)
    args = parser.parse_args()
    if not 0 <= args.at_ms <= MAX_WAIT_MS or args.at_ms % STEP_MS:
        parser.error("time must be on the native step grid and within the wait limit")
    runtime = NativePulseRuntime(args.install)
    if not runtime.verify_available() or not catalog():
        raise SystemExit("Pinned Pulse runtime or condition lock unavailable")
    for condition in [None] + [item["id"] for item in catalog()]:
        session = runtime.open_condition(condition) if condition else runtime.open()
        session.advance(args.at_ms)
        blob = session.snapshot()
        panels = {panel: read_native(runtime, blob, session.source_ms, session.values, panel)
                  for panel in ("pulse-hemodynamics-v1", "pulse-gas-v1")}
        print(json.dumps({"condition": condition or "baseline", "source_time_ms": session.source_ms,
                          "vitals": session.values, "panels": panels}, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
