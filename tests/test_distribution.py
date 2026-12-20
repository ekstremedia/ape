"""Verify release contents and upgrades with no network or real installations."""

import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
import bundles
import updates
from render import DEFAULTS, SHORTCUTS, render


class Downloads(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        bundles.build("v1.2.3", self.out)

    def test_release_integrity(self):
        sums = (self.out / "SHA256SUMS").read_bytes()
        for line in sums.decode().splitlines():
            digest, name = line.split()
            self.assertEqual(
                hashlib.sha256((self.out / name).read_bytes()).hexdigest(), digest
            )
        bundles.build("v1.2.3", self.out)
        self.assertEqual((self.out / "SHA256SUMS").read_bytes(), sums)
        bundles.build("preview-12", self.out)
        catalog = json.loads((self.out / "marketplace.json").read_text())
        (entry,) = catalog["plugins"]
        self.assertEqual(entry["version"], "0.0.0-preview.12")
        self.assertIn("/preview-12/", entry["source"]["url"])
        asset = (self.out / "ape-claude-plugin.zip").read_bytes()
        self.assertEqual(hashlib.sha256(asset).hexdigest(), entry["source"]["sha256"])
        for tag in ("main", "v1", "preview-0", "v1.2.3/../../bad"):
            with self.assertRaises(ValueError):
                bundles.build(tag, self.out)

    def test_manual_payloads_match_installer(self):
        for choice in (*DEFAULTS, "all"):
            with ZipFile(self.out / f"ape-{choice}.zip") as package:
                expected = {"LICENSE", "VERSION"}
                for client in DEFAULTS if choice == "all" else [choice]:
                    for scope in ("local", "global"):
                        files = render(
                            client, DEFAULTS[client], global_install=scope == "global"
                        )
                        for name, body in files.items():
                            path = f"{scope}/{name}"
                            expected.add(path)
                            self.assertEqual(package.read(path), body.encode(), path)
                self.assertEqual(set(package.namelist()), expected)

    def test_manual_handoffs_when_shortcuts_are_taken(self):
        with ZipFile(self.out / "ape-all.zip") as archive:
            for scope in ("local", "global"):
                for folder, prefix in (
                    (".claude", "/ape:"),
                    (".agents", "$ape-"),
                    (".agents" if scope == "local" else ".gemini/config", "/ape-agy-"),
                ):
                    path = f"{scope}/{folder}/skills/{prefix[1:]}make-plan/SKILL.md"
                    text = archive.read(path).decode()
                    for action in ("execute-plan", "run-plan"):
                        self.assertIn(f"{prefix}{action} <path>", text)

    def test_claude_run_log(self):
        direct = self.out / "local/.claude/skills/ape:run-plan"
        plugin = self.out / "plugin"
        with ZipFile(self.out / "ape-claude.zip") as archive:
            archive.extractall(self.out)
        with ZipFile(self.out / "ape-claude-plugin.zip") as archive:
            archive.extractall(plugin)
        for name in ("hooks/hooks.json", "hooks/register.ts"):
            self.assertEqual((plugin / name).read_bytes(), (direct / name).read_bytes())
        hook = (direct / "hooks/register.ts").read_text()
        marker = hook.split("const MARKER = '")[1].split("'")[0]
        self.assertIn("Ape", marker)
        for root, skill, prefix in (
            (direct, direct / "SKILL.md", ""),
            (plugin, plugin / "skills/run-plan/SKILL.md", "ape:"),
        ):
            text = skill.read_text()
            self.assertIn(marker, text)
            self.assertIn("Run: $ARGUMENTS", text)
            self.assertIn(f"agent: {prefix}ape-orchestrator", text)
            self.assertIn(prefix + "ape-reviewer", text)
            if (
                shutil.which("node")
                and subprocess.run(
                    ["node", "-e", "process.exit(process.features.typescript ? 0 : 1)"],
                    check=False,
                ).returncode
                == 0
            ):
                script = Path(__file__).with_name("run-log.mjs")
                subprocess.run(["node", script, root, skill, prefix], check=True)

    def test_plugin_procedures_and_roles(self):
        for client, roles in DEFAULTS.items():
            files = render(client, roles, global_install=True)
            prefix = "plugins/ape/" if client == "codex" else ""
            with ZipFile(self.out / f"ape-{client}-plugin.zip") as package:
                metadata = (
                    ".claude-plugin/plugin.json"
                    if client == "claude"
                    else "plugin.json"
                )
                self.assertEqual(
                    json.loads(package.read(prefix + metadata))["version"], "1.2.3"
                )
                if client == "codex":
                    self.assertNotIn(prefix + "agents/openai.yaml", package.namelist())
                    for name in SHORTCUTS.values():
                        self.assertEqual(
                            package.read(prefix + f"skills/{name}/agents/openai.yaml"),
                            b"policy:\n  allow_implicit_invocation: false\n",
                        )
                for path, body in files.items():
                    if "/agents/" in path and "/skills/" not in path:
                        self.assertEqual(
                            package.read(prefix + "agents/" + Path(path).name),
                            body.encode(),
                        )
                    if "/scripts/" in path:
                        self.assertEqual(
                            package.read(
                                prefix
                                + "skills/execute-plan/scripts/"
                                + Path(path).name
                            ),
                            body.encode(),
                        )
                    if Path(path).parent.name not in SHORTCUTS.values():
                        continue
                    name = Path(path).parent.name
                    if client == "codex":
                        filename = (
                            "EXECUTE.md" if name == "execute-plan" else "SKILL.md"
                        )
                        body = files[f".agents/skills/ape-{name}/{filename}"].replace(
                            f"name: ape-{name}\n", f"name: {name}\n", 1
                        )
                    actual = package.read(
                        prefix + "skills/" + name + "/SKILL.md"
                    ).decode()
                    self.assertNotIn("{{", actual)
                    if client == "claude":
                        if name == "run-plan":
                            self.assertIn("agent: ape:ape-orchestrator", actual)
                        actual = actual.replace("ape:ape-", "ape-").replace(
                            "/ape:", "/"
                        )
                    # Installation paths and namespaces vary. Every other
                    # instruction including model bindings must be identical.
                    if client == "codex" and name == "run-plan":
                        sibling = "`../execute-plan/SKILL.md` relative to this skill directory"
                        self.assertIn(sibling, actual)
                        actual = actual.replace(
                            sibling, "`~/.agents/skills/ape-execute-plan/EXECUTE.md`"
                        )
                    actual = re.sub(r"Replace <skill-dir>[^\n]*\n\n", "", actual)
                    body = body.split("\nIf the short execution command")[0]
                    for text in [actual, body]:
                        self.assertNotIn("ape install", text)
                    pattern = r'python3 "[^"]*scripts/(?:native|preflight).py"'
                    self.assertEqual(
                        re.sub(pattern, "HELPER", actual),
                        re.sub(pattern, "HELPER", body),
                    )


class Updates(unittest.TestCase):
    def test_release_channels(self):
        def select(data, preview):
            with patch.object(
                updates, "urlopen", return_value=io.BytesIO(json.dumps(data).encode())
            ):
                return updates.latest(preview)

        self.assertEqual(select({"tag_name": "v2.0.1"}, False), "v2.0.1")
        releases = [
            {"tag_name": "preview-" + n, "prerelease": True} for n in ("9", "10", "-1")
        ]
        releases.append({"tag_name": "preview-15", "draft": True, "prerelease": True})
        self.assertEqual(select(releases, True), "preview-10")
        for invalid in ["main", "preview-1", "v2.0.1\n", "--upload-pack=bad"]:
            with self.assertRaises(ValueError):
                select({"tag_name": invalid}, False)
        with self.assertRaises(ValueError):
            select([], True)

    def test_fast_forward_and_local_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            origin = Path(folder).resolve() / "source"
            work = origin.with_name("clone")

            def git(*args, cwd=origin):
                subprocess.run(
                    [
                        "git",
                        "-c",
                        "user.name=Test",
                        "-c",
                        "user.email=test@example.org",
                        *args,
                    ],
                    cwd=cwd,
                    check=True,
                    capture_output=True,
                )

            origin.mkdir()
            git("init", "-b", "main")
            (origin / "info").write_text("first")
            git("add", "info")
            git("commit", "-m", "one")
            git("tag", "v1.0.0")
            git("clone", str(origin), str(work))
            (origin / "info").write_text("second")
            git("commit", "-am", "two")
            git("tag", "v1.1.0")
            with (
                patch.object(updates, "ROOT", work),
                patch.object(updates, "ORIGIN", str(origin)),
                patch.object(updates, "latest", return_value="v1.1.0") as latest,
            ):
                (work / "info").write_text("mine")
                with self.assertRaisesRegex(ValueError, "clean"):
                    updates.upgrade(False, False)
                self.assertEqual((work / "info").read_text(), "mine")
                (work / "info").write_text("first")
                updates.upgrade(False, True)
                self.assertEqual((work / "info").read_text(), "first")
                updates.upgrade(False, False)
                latest.return_value = "v1.0.0"
                with self.assertRaisesRegex(ValueError, "older"):
                    updates.upgrade(False, False)
                self.assertEqual((work / "info").read_text(), "second")
            (work / "plans").mkdir()
            (work / "plans/.ape-abc.lock").touch()
            with self.assertRaisesRegex(ValueError, "lock"):
                updates.ensure_idle(work)
