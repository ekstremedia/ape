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
            self.assertEqual(sum(p.endswith("SKILL.md") for p in files), 6)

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
            prefix = "ape-agy-" if client == "agy" else "ape-"
            for rule in (
                "legacy bare Status",
                prefix + "senior-implementer",
                prefix + "advisor",
                "blocked",
                "staged and unstaged",
                "fresh independent review",
                "global checks",
                "after compaction",
                "native.py",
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
            APE_AUTO_UPDATE="",
        )
        subprocess.run(
            ["git", "init", "-q"], cwd=self.project, env=self.env, check=True
        )
        for client in DEFAULTS:
            path = self.root / client
            path.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            path.chmod(0o755)
        self.fake_agy()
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

    def test_welcome_is_read_only_and_pipe_safe(self):
        (self.root / "agy").write_text("#!/bin/sh\ntouch invoked\n")
        out = self.ape()
        self.assertIn("Agent Plan and Execute", out)
        self.assertIn("ape install", out)
        self.assertIn("ape execute plans/Login.md", out)
        self.assertNotIn("\x1b", out)
        self.assertFalse((self.project / "invoked").exists())
        self.assertFalse((self.home / ".ape").exists())

    def test_welcome_reports_installation_scope(self):
        self.ape("install", "--agent", "claude")
        self.ape("install", "--agent", "codex", "--local")
        self.project = self.project / "nested"
        self.project.mkdir()
        out = self.ape()
        self.assertRegex(out, r"Claude Code +global")
        self.assertRegex(out, r"Codex +project")
        self.assertRegex(out, r"Antigravity +available")

    def test_help_and_errors(self):
        out = self.ape("--help")
        for name in ("plan", "uninstall", "resume", "claim", "build"):
            self.assertIn(name, out)
        self.assertNotIn("{install,", out)
        plan_help = " ".join(self.ape("plan", "--help").split())
        self.assertIn('ape plan Login "Add a login page"', plan_help)
        self.assertIn("plans/Login.md", plan_help)
        self.assertIn("--recover", self.ape("resume", "-h"))
        self.assertIn("usage:", self.ape("execute", fail=True))
        self.assertIn("invalid choice", self.ape("typo", fail=True))

    def test_default_install_completes_partial_setup_without_other_clis(self):
        (self.root / "claude").unlink()
        (self.root / "agy").unlink()
        self.ape("install", "--agent", "codex")
        self.ape("update", "--offline")
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".gemini").exists())
        self.ape("install")
        self.assertTrue((self.home / ".claude/skills/ape:plan/SKILL.md").is_file())
        self.assertTrue(
            (self.home / ".gemini/config/skills/ape-agy-plan/SKILL.md").is_file()
        )
        self.assertIn("0 files", self.ape("install"))
        self.assertIn("not on PATH", self.ape("doctor"))
        self.assertIn("not on PATH", self.ape("doctor", "--agent", "agy", fail=True))
        self.assertIn("$ape-plan", self.ape("plan", "X", "the change"))
        self.ape("plan", "X", "the change", "--agent", "claude", fail=True)

    def test_automatic_update_stops_before_network_on_active_claim(self):
        self.ape("install", "--local")
        token = self.ape("claim", self.plan).strip()
        self.env["APE_AUTO_UPDATE"] = "preview"
        response = self.ape("plan", "X", "test", fail=True)
        self.assertIn("Checking preview", response)
        self.assertIn("active plan locks", response)
        self.ape("release", self.plan, token)
        self.env["APE_AUTO_UPDATE"] = "unknown"
        self.assertIn("APE_AUTO_UPDATE", self.ape("plan", "X", "test", fail=True))
        self.assertIn(
            "launcher-claim", self.ape("resume", self.plan, "--agent", "codex")
        )

    def test_local_install_without_any_clients(self):
        for client in DEFAULTS:
            (self.root / client).unlink()
        self.ape("install", "--local")
        self.assertFalse((self.home / ".ape").exists())
        for client in DEFAULTS:
            self.assertTrue((self.project / f".ape/{client}.json").exists())
        self.ape("doctor", "--local", fail=True)
        self.assertIn("PATH", self.ape("plan", "X", "example", fail=True))

    def test_roundtrip_and_coexistence(self):
        old = self.home / ".claude/agents/implementer.md"
        old.parent.mkdir(parents=True)
        old.write_text("existing")
        self.ape("install")
        self.assertIn("0 files", self.ape("install"))
        self.ape("doctor")
        worker = self.home / ".codex/agents/ape-implementer.toml"
        worker.write_text("custom")
        self.ape("update", "--offline")
        self.ape("uninstall", "--agent", "claude")
        self.assertTrue((self.home / ".agents/skills/ape-plan/SKILL.md").exists())
        self.ape("uninstall")
        self.assertEqual(worker.read_text(), "custom")
        self.assertEqual(old.read_text(), "existing")
        self.assertTrue(self.plan.exists())

    def test_invalid_config(self):
        self.ape("install")
        (self.home / ".ape/config.toml").write_text('[claude]\nplanner=["--bad","low"]')
        self.ape("update", "--offline", fail=True)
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
        self.assertIn("another ape", self.ape("install"))
        self.assertIn("another ape", self.ape("doctor"))
        self.assertTrue((self.home / ".claude/skills/make-plan/SKILL.md").exists())
        self.assertEqual(other.read_text(), "#!/bin/sh\nexit 1\n")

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

    def fake_agy(self, models="gemini-4-neon-high gemini-4-carbon-medium"):
        (self.root / "agy").write_text(
            "#!/bin/sh\n"
            'if [ "$1" = models ]; then\n'
            f'  for model in {models}; do printf "%s\\tGemini\\n" "$model"; done\n'
            "  exit 0\nfi\n"
            'printf "%s\\n" "$@"\n'
        )

    def test_agy_lifecycle(self):
        self.ape("install", "--agent", "both")
        self.assertFalse((self.home / ".gemini").exists())
        self.ape("install", "--agent", "all")
        self.ape("doctor", "--agent", "all")
        google = self.home / ".gemini/config"
        self.assertTrue((google / "skills/ape-agy-plan/SKILL.md").is_file())
        review = (google / "agents/ape-agy-reviewer.md").read_text()
        self.assertIn("excludeDefaultComponents: true", review)
        self.assertIn("model: pro", review)
        self.assertNotIn("run_command", review)
        self.assertNotIn("write_file", review)
        self.ape("update", "--offline", "--agent", "agy")
        self.ape("uninstall", "--agent", "agy")
        self.ape("doctor", "--agent", "both")
        self.assertFalse(list(google.rglob("*.md")))

    def test_agy_project_handoffs(self):
        self.ape("install", "--local", "--agent", "all")
        skills = self.project / ".agents/skills"
        self.assertTrue((skills / "ape-agy-plan/SKILL.md").exists())
        planned = self.ape("plan", "First", "work item", "--agent", "agy")
        self.assertIn("--model\ngemini-4-neon-high\n--effort\nhigh", planned)
        self.assertIn("--prompt-interactive\n/ape-agy-plan First work item", planned)
        for client in ("claude", "codex", "agy"):
            out = self.ape("resume", self.plan, "--agent", client)
            self.assertIn("launcher-claim=", out)
        self.assertIn("gemini-4-carbon-medium\n--effort\nmedium", out)
        self.assertIn('/ape-agy-execute "Old plan.md"', out)
        self.assertNotIn("--continue", out)
        self.assertNotIn("--dangerously", out)
        self.ape("uninstall", "--agent", "agy", "--local")
        self.assertTrue((skills / "ape-plan/SKILL.md").is_file())
        self.ape("doctor", "--local", "--agent", "both")

    def test_agy_override_and_unavailable_model(self):
        self.ape("install", "--agent", "agy")
        config = self.home / ".ape/config.toml"
        config.write_text('[agy]\nplanner=["other-high","high"]')
        self.ape("refresh")
        self.assertIn("other-high", self.ape("doctor", fail=True))
        self.ape("plan", "X", "something", fail=True)
        self.fake_agy("other-high gemini-4-carbon-medium")
        self.assertIn("--model\nother-high", self.ape("plan", "X", "something"))
        for bad in ('planner=["other-high","low"]', 'reviewer=["unknown","native"]'):
            config.write_text("[agy]\n" + bad)
            self.ape("refresh", fail=True)

    def test_agy_login_failure_precedes_claim(self):
        self.ape("install", "--agent", "agy")
        (self.root / "agy").write_text("#!/bin/sh\nexit 1\n")
        result = self.ape("execute", self.plan, "--agent", "agy", fail=True)
        self.assertIn("agy login", result)
        self.assertNotIn("Requested agy", result)
        self.assertFalse(list(self.project.glob(".ape-*.lock")))
        self.ape("uninstall", "--agent", "agy")

    def test_agy_role_bindings(self):
        self.ape("install", "--local", "--agent", "agy")
        directory = self.project / ".agents"
        roles = directory / "agents"
        for name in ("advisor", "researcher", "reviewer"):
            contents = (roles / f"ape-agy-{name}.md").read_text()
            self.assertIn("tools:\n  - read_file\n  - send_message\n---", contents)
        senior = roles / "ape-agy-senior-implementer.md"
        self.assertIn("model: pro", senior.read_text())
        (self.project / ".ape/config.toml").write_text(
            '[agy]\nsenior-implementer=["inherit","native"]'
        )
        self.ape("refresh", "--local")
        self.assertIn("model: inherit", senior.read_text())
        skill = (directory / "skills/ape-agy-execute/SKILL.md").read_text()
        self.assertIn("ape-agy-reviewer", skill)
        self.assertIn("incomplete review", skill)
        self.assertNotIn("ape-implementer", skill)

    def test_native_shortcuts_without_ape_on_path(self):
        self.ape("install", "--local")
        for root in (".agents", ".claude"):
            for name in ("make-plan", "execute-plan", "run-plan"):
                path = self.project / root / "skills" / name / "SKILL.md"
                text = path.read_text()
                self.assertIn(f"name: {name}", text)
                self.assertNotIn("ape execute ", text)
        helpers = list(self.project.glob(".*/skills/*/scripts/native.py"))
        self.assertEqual(len(helpers), 3)
        for helper in helpers:

            def invoke(*args, helper=helper):
                return subprocess.run(
                    [sys.executable, helper, *args],
                    cwd=self.project,
                    env=self.env,
                    capture_output=True,
                    text=True,
                    check=True,
                    input="Review this diff.",
                ).stdout

            token = invoke("claim", self.plan).strip()
            self.assertEqual(len(token), 24)
            self.ape("claim", self.plan, fail=True)
            invoke("release", self.plan, token)
            self.assertFalse(list(self.project.glob(".ape-*.lock")))
            if (helper.parent / "reviewer.md").exists():
                self.assertIn(
                    "--sandbox\nread-only", invoke("review", self.plan, "model", "high")
                )

    def test_existing_shortcuts_are_preserved(self):
        skill = self.home / ".claude/skills/make-plan/SKILL.md"
        command = self.home / ".claude/commands/execute-plan.md"
        for path in (skill, command):
            path.parent.mkdir(parents=True)
            path.write_text("my workflow")
        self.assertIn("Keep existing command", self.ape("install"))
        self.assertFalse((self.home / ".claude/skills/execute-plan/SKILL.md").exists())
        planner = self.home / ".claude/skills/ape:plan/SKILL.md"
        self.assertIn("/ape:execute <path>", planner.read_text())
        self.assertNotIn("/execute-plan <path>", planner.read_text())
        self.ape("update", "--offline")
        self.ape("doctor")
        self.ape("uninstall")
        for path in (skill, command):
            self.assertEqual(path.read_text(), "my workflow")

    def test_shared_local_commands_survive_each_uninstall_order(self):
        path = self.project / ".agents/skills/make-plan/SKILL.md"
        for first, second in [("codex", "agy"), ("agy", "codex")]:
            self.ape("install", "--local", "--agent", first)
            self.ape("install", "--local", "--agent", second)
            self.ape("uninstall", "--local", "--agent", first)
            self.assertTrue(path.is_file())
            self.ape("doctor", "--local", "--agent", second)
            self.ape("uninstall", "--local", "--agent", second)
            self.assertFalse(path.exists())
