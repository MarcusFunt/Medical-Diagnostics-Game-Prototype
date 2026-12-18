"""Exercise the JSON-lines boundary under a Windows-style legacy code page."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

BACKEND = Path(__file__).with_name("backend.py")


class UnicodeBoundaryTests(unittest.TestCase):
    def test_utf8_survives_legacy_console_encoding_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "unicode.sqlite"
            env = {**os.environ, "GAME_DB_PATH": str(database), "PYTHONIOENCODING": "cp1252",
                   "PYTHONUTF8": "0", "PYTHONDONTWRITEBYTECODE": "1"}
            env.pop("GAME_PULSE_INSTALL", None)

            def call(request):
                process = subprocess.run([sys.executable, str(BACKEND)],
                    input=(json.dumps(request, ensure_ascii=False) + "\n").encode("utf-8"),
                    capture_output=True, env=env, timeout=30)
                self.assertEqual(process.returncode, 0, process.stderr)
                return json.loads(process.stdout.decode("utf-8"))["data"]

            bootstrap = call({"op": "bootstrap"})
            database_id = bootstrap["database_id"]
            start = call({"op": "start", "database_id": database_id, "case_id": "Fixture-A"})
            play = start["playthrough_id"]
            def command(kind, payload, revision):
                return call({"op": "command", "database_id": database_id, "playthrough_id": play,
                    "command_id": kind, "expected_revision": revision, "kind": kind, "payload": payload})

            text = "rødgrød 😁 中文"
            submitted = command("submit_diagnosis", {
                "leading_diagnosis": "DX-A", "differential": ["DX-A"], "reasoning": text}, 0)
            self.assertEqual(submitted["receipt"]["status"], "committed")
            reviewed = command("review_case", {"rating": 4, "comment": text}, 1)
            self.assertEqual(reviewed["receipt"]["status"], "committed")
            reopened = call({"op": "bootstrap", "playthrough_id": play})["projection"]["data"]
            self.assertEqual(reopened["submission"]["reasoning"], text)
            self.assertEqual(reopened["review"]["comment"], text)
            with closing(sqlite3.connect(database)) as db:
                state = json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])
            self.assertEqual(state["plays"][play]["submission"]["reasoning"], text)
            self.assertEqual(state["plays"][play]["review"]["comment"], text)


if __name__ == "__main__":
    unittest.main()
