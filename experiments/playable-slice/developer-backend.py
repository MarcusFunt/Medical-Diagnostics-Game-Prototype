"""Private JSON-lines bridge. The loopback server authenticates every call."""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parent / "gate-a"))
from developer_sandbox import DeveloperSandbox
from port import Actor


def main():
    sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    try:
        line = sys.stdin.readline(65537)
        if not line or len(line) > 65536:
            raise ValueError()
        request = json.loads(line)
        store = DeveloperSandbox(os.environ["GAME_DEVELOPER_DB_PATH"], os.environ["GAME_DB_PATH"])
        response = store.handle(Actor("local-developer", "developer"), request)
    except (ValueError, KeyError, TypeError):
        response = {"status": "invalid_request"}
    except Exception:
        response = {"status": "storage_failed"}
    print(json.dumps({"type": "result", "data": response}, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
