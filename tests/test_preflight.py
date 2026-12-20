"""Exercise the installed helper against isolated Codex turn records."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
from render import DEFAULTS, render


class Preflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.thread = "11111111-1111-1111-1111-111111111111"
        self.log = (
            self.home / f"sessions/2026/12/20/rollout-session-{self.thread}.jsonl"
        )
        self.log.parent.mkdir(parents=True)
        files = render("codex", dict(DEFAULTS["codex"], orchestrator=["custom", "low"]))
        folder = ".agents/skills/ape-execute-plan/"
        self.helper = self.home / "preflight.py"
        self.helper.write_text(files[folder + "scripts/preflight.py"])
        self.assertIn('preflight.py" custom low', files[folder + "EXECUTE.md"])
        self.record("session_meta", id=self.thread)

    def record(self, kind, **data):
        with self.log.open("a") as file:
            print(json.dumps({"type": kind, "payload": data}), file=file)

    def run_check(self, mismatch=False):
        result = subprocess.run(
            [sys.executable, self.helper, "custom", "low"],
            env=dict(
                os.environ, CODEX_HOME=str(self.home), CODEX_THREAD_ID=self.thread
            ),
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, int(mismatch), result.stderr)
        self.assertNotIn("private message", result.stdout)
        return result.stdout

    def test_first_turn_and_resume(self):
        self.record("event_msg", type="task_started", turn_id="a")
        self.record("turn_context", turn_id="a", model="custom", effort="low")
        self.record("event_msg", type="user_message", message="private message")
        self.assertIn("turn_context: custom at low", self.run_check())
        self.record("event_msg", type="task_complete")
        self.record("event_msg", type="task_started", turn_id="b")
        self.assertIn("unverified", self.run_check())
        self.record("turn_context", turn_id="b", model="custom", effort="high")
        self.assertIn(
            "codex --model custom -c 'model_reasoning_effort=\"low\"'",
            self.run_check(True),
        )
        self.record("turn_context", turn_id="b", model="other", effort="low")
        self.assertIn("Main mismatch", self.run_check(True))

    def test_missing_incomplete_and_unrelated_context(self):
        self.record("event_msg", type="task_started", turn_id="c")
        self.record("turn_context", turn_id="a", model="other", effort="high")
        self.assertIn("unverified", self.run_check())
        self.record("turn_context", turn_id="c", model="custom")
        self.assertIn("unverified", self.run_check())
        self.log.write_text("private message")
        self.assertIn("unverified", self.run_check())
        self.log.unlink()
        self.assertIn("unverified", self.run_check())
