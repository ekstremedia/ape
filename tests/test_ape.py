"""Integration tests never use the caller's home or paid clients."""

import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
from render import DEFAULTS, render
from session import launch


class NativeFiles(unittest.TestCase):
    def test_all_roles_and_commands(self):
        for client, roles in DEFAULTS.items():
            files = render(client, roles)
            self.assertEqual(files, render(client, roles))
            for path, content in files.items():
                if path.endswith(".toml"):
                    agent = tomllib.loads(content)
                    role = agent["name"].removeprefix("ape-")
                    self.assertEqual(
                        [agent["model"], agent["model_reasoning_effort"]], roles[role]
                    )
                if path.endswith(".json"):
                    json.loads(content)
                if path.endswith("SKILL.md"):
                    self.assertNotIn("{{", content)
            self.assertEqual(sum(p.endswith("SKILL.md") for p in files), 3)

    def test_handoff(self):
        files = render("claude", DEFAULTS["claude"])
        folder = ".claude/skills/ape:run/"
        skill = files[folder + "SKILL.md"]
        hook = files[folder + "hooks/register.ts"]
        marker = hook.split("const MARKER = '")[1].split("'")[0]
        self.assertIn(marker, skill)
        self.assertIn("agent: ape-orchestrator", skill)
        self.assertIn("context: fork", skill)
        self.assertIn("const REVIEWER = 'ape-reviewer'", hook)

    def test_gates_and_legacy_plan_support(self):
        for client, roles in DEFAULTS.items():
            files = render(client, roles)
            (procedure,) = [
                v for k, v in files.items() if k.endswith("execute/SKILL.md")
            ]
            for rule in (
                "legacy bare Status",
                "ape-senior-implementer",
                "ape-advisor",
                "blocked",
                "staged and unstaged",
                "fresh independent review",
                "global checks",
                "after compaction",
                "ape claim",
            ):
                self.assertIn(rule, procedure)


class Installation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.project = self.root / "repo with spaces"
        self.project.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=f"{self.root}:/usr/bin:/bin",
            GIT_CONFIG_NOSYSTEM="1",
        )
        subprocess.run(
            ["git", "init", "-q"], cwd=self.project, env=self.env, check=True
        )
        for client in DEFAULTS:
            path = self.root / client
            path.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            path.chmod(0o755)
        self.plan = self.project / "Old plan.md"
        self.plan.write_text("## Phase 1\n- [ ] Status\n")

    def ape(self, *args, fail=False):
        result = subprocess.run(
            [sys.executable, ROOT / "cli/main.py", *args],
            env=self.env,
            cwd=self.project,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(bool(result.returncode), fail, result.stderr + result.stdout)
        return result.stdout + result.stderr

    def test_roundtrip_and_coexistence(self):
        old = self.home / ".claude/agents/implementer.md"
        old.parent.mkdir(parents=True)
        old.write_text("existing")
        self.ape("install")
        self.assertIn("0 files", self.ape("install"))
        self.ape("doctor")
        worker = self.home / ".codex/agents/ape-implementer.toml"
        worker.write_text("custom")
        self.ape("update")
        self.ape("uninstall", "--agent", "claude")
        self.assertTrue((self.home / ".agents/skills/ape-plan/SKILL.md").exists())
        self.ape("uninstall")
        self.assertEqual(worker.read_text(), "custom")
        self.assertEqual(old.read_text(), "existing")
        self.assertTrue(self.plan.exists())

    def test_invalid_config(self):
        self.ape("install")
        (self.home / ".ape/config.toml").write_text('[claude]\nplanner=["--bad","low"]')
        self.ape("update", fail=True)
        self.ape("uninstall")

    def test_no_partial_install_on_collision(self):
        path = self.home / ".codex/agents/ape-reviewer.toml"
        path.parent.mkdir(parents=True)
        path.write_text("owned by user")
        self.ape("install", fail=True)
        self.assertFalse((self.home / ".claude").exists())
        self.assertEqual(path.read_text(), "owned by user")

    def test_overrides_staleness_and_launch(self):
        self.ape("install", "--local")
        (self.home / ".ape").mkdir()
        (self.home / ".ape/config.toml").write_text(
            '[codex]\norchestrator=["user","low"]'
        )
        path = self.project / ".ape/config.toml"
        path.write_text('[codex]\norchestrator=["project","medium"]')
        self.ape("doctor", "--local", fail=True)
        self.ape("refresh", "--local")
        out = self.ape("execute", self.plan.name, "--agent", "codex", "--interactive")
        self.assertIn("--model\nproject", out)
        self.assertIn('$ape-execute "Old plan.md" interactive', out)
        self.assertFalse(list(self.project.glob(".ape-*.lock")))
        self.assertIn("/ape:plan Fix the bug", self.ape("plan", "Fix", "the bug"))
        self.assertIn("--sandbox\nread-only", self.ape("review", self.plan.name))
        self.ape("uninstall", "--local")
        self.assertTrue(path.exists())

    def test_claim_prevents_overlap(self):
        token = self.ape("claim", self.plan).strip()
        self.ape("claim", self.plan, fail=True)
        self.ape("release", self.plan, "other")
        self.ape("claim", self.plan, fail=True)
        self.ape("release", self.plan, token)
        self.ape("claim", self.plan)
        self.ape("unlock", self.plan)

    def test_recovery_requires_progress_and_stops_on_block(self):
        from argparse import Namespace

        args = Namespace(
            action="resume", target=self.plan, interactive=False, recover=True
        )

        def change(*_):
            with self.plan.open("a") as file:
                file.write("checkpoint\n")
            return 1

        for status, count in (("pending", 3), ("blocked", 1)):
            self.plan.write_text("- [ ] Status: " + status + "\n")
            with patch("session.foreground", side_effect=change) as run:
                self.assertEqual(
                    launch(args, "codex", DEFAULTS["codex"], self.project), 1
                )
                self.assertEqual(run.call_count, count)
        with patch("session.foreground", return_value=1) as run:
            launch(args, "codex", DEFAULTS["codex"], self.project)
            self.assertEqual(run.call_count, 1)

    def test_command_collision(self):
        other = self.root / "ape"
        other.write_text("#!/bin/sh\nexit 1\n")
        other.chmod(0o755)
        self.assertIn("another ape", self.ape("install", fail=True))
        self.assertTrue(other.is_file())

    def test_symlinked_destinations(self):
        folder = self.home / ".codex/agents"
        folder.mkdir(parents=True)
        target = self.root / "personal"
        target.write_text("untouched")
        (folder / "ape-reviewer.toml").symlink_to(target)
        self.ape("install", fail=True)
        self.assertEqual(target.read_text(), "untouched")

    def test_reject_external_plan(self):
        path = self.root / "external.md"
        path.write_text("- [ ] Status")
        (self.project / "alias.md").symlink_to(path)
        self.assertIn(
            "inside this repository", self.ape("claim", "alias.md", fail=True)
        )

    def test_user_defaults(self):
        (self.home / ".ape").mkdir()
        (self.home / ".ape/config.toml").write_text(
            '[claude]\nplanner=["custom","medium"]'
        )
        self.ape("install", "--agent", "claude")
        self.assertIn("custom\n--effort\nmedium", self.ape("plan", "Example", "test"))
        self.assertIn(
            "run ape install",
            self.ape("resume", self.plan, "--agent", "codex", fail=True),
        )
