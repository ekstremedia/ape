"""Review evidence against real Git fixtures. Never touches the caller's home."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
from render import DEFAULTS, render

HELPER = ROOT / "cli/native.py"
SECRET = "hunter2-do-not-read"
FAKE_CODEX = {
    "success": """#!/bin/sh
packet=$(sed -n 's/^Evidence packet: //p')
echo "No findings."
[ -z "$packet" ] || tail -n 1 "$packet" | sed 's/Evidence ID:/Evidence:/'
""",
    "unconfirmed": "#!/bin/sh\ncat >/dev/null\necho 'No findings.'\n",
    "empty": "#!/bin/sh\ncat >/dev/null\n",
    "failed": "#!/bin/sh\ncat >/dev/null\necho 'No findings.'\nexit 3\n",
}


FAKE_CODEX["id-only"] = FAKE_CODEX["success"].replace("No findings.", "")
FAKE_CODEX["incomplete"] = FAKE_CODEX["success"].replace(
    "No findings.", "Review incomplete."
)


FAKE_CODEX["partial"] = FAKE_CODEX["success"].replace(
    "No findings.", "1 finding. Review incomplete."
)


FAKE_CODEX["second-line"] = FAKE_CODEX["success"].replace(
    "No findings.", "No findings.\nReview incomplete."
)


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        # Run the helper as installed: reviewer.md sits beside native.py.
        self.scripts = self.tmp / "scripts"
        self.scripts.mkdir()
        (self.scripts / "native.py").write_text(HELPER.read_text())
        (self.scripts / "reviewer.md").write_text("Review only.\n")
        (self.tmp / "home").mkdir()
        self.repo = self.tmp / "repo with spaces"
        self.repo.mkdir()
        self.env = dict(
            {k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            HOME=str(self.tmp / "home"),
            PATH=f"{self.bin}:/usr/bin:/bin",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.invalid",
            APE_AUTO_UPDATE="",
        )
        self.git("init", "-q", "-b", "main")
        self.write("app.py", "print('base')\n")
        self.write("notes.txt", "user notes\n")
        self.write("plans/My plan.md", "# Plan\n\n## Phase 1\n- [ ] Status\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Base")
        self.plan_base = self.rev("HEAD")
        self.write(
            "plans/My plan.md",
            f"# Plan\n\n## Plan metadata\n\n- **Base commit:** {self.plan_base}\n"
            "- **Branch:** main\n\n## Phase 1\n- [ ] Status\n",
        )
        self.git("commit", "-q", "-am", "Write the plan")
        self.plan = self.repo / "plans/My plan.md"
        self.start = self.rev("HEAD")
        # The user's edit predates the phase and is recorded as protected.
        self.write("notes.txt", "user notes\nuser edit before the phase\n")

    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def rev(self, name):
        return self.git("rev-parse", name).strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def helper(self, *args, fail=False, stdin=""):
        result = subprocess.run(
            [sys.executable, self.scripts / "native.py", *map(str, args)],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            input=stdin,
            check=False,
        )
        self.assertEqual(bool(result.returncode), fail, result.stderr + result.stdout)
        return result.stdout + result.stderr

    def phase_work(self):
        self.write("app.py", "print('first')\n")
        self.git("commit", "-q", "-m", "First phase commit", "app.py")
        self.write("lib/util.py", "VALUE = 1\n")
        self.git("add", "lib/util.py")
        self.git("commit", "-q", "-m", "Second phase commit")
        self.write("dir with space/staged file.txt", "staged content\n")
        self.git("add", "dir with space/staged file.txt")
        self.write("app.py", "print('unstaged')\n")
        self.write("new file.txt", "brand new\n")
        self.write(".env", SECRET + "\n")
        outside = self.tmp / "outside"
        outside.write_text(SECRET + "\n")
        (self.repo / "link out").symlink_to(outside)

    def snapshot(self):
        files = {}
        for path in sorted(self.repo.rglob("*")):
            relative = path.relative_to(self.repo).as_posix()
            if relative.startswith((".git/", ".ape/")) or path.is_dir():
                continue
            files[relative] = (
                os.readlink(path) if path.is_symlink() else path.read_bytes()
            )
        index = (self.repo / ".git/index").read_bytes()
        return files, index, self.git("status", "--porcelain", "-z")

    def packets(self):
        return sorted((self.repo / ".ape/reviews").glob("*"))

    def evidence_id(self, packet):
        return re.search(r"Evidence ID: (\w+)\n\Z", packet.read_text()).group(1)

    def test_packet_holds_every_kind_of_change(self):
        self.phase_work()
        token = self.helper("claim", self.plan).strip()
        other = self.repo / ".ape/reviews/review-0123456789abcdef.md"
        other.parent.mkdir(parents=True)
        other.write_text("another review\n")
        before = self.snapshot()
        out = self.helper(
            "evidence", self.plan, "--base", self.start, "--protected", "notes.txt"
        )
        path, key = out.splitlines()
        packet = Path(path)
        self.assertEqual(packet.parent, self.repo / ".ape/reviews")
        self.assertEqual(packet.stat().st_mode & 0o777, 0o600)
        text = packet.read_text()
        for expected in (
            f"Reviewed revision: {self.rev('HEAD')}",
            f"Base: {self.start}",
            "First phase commit",
            "Second phase commit",
            "+print('first')",
            "+VALUE = 1",
            '## Staged changes\n\n- A "dir with space/staged file.txt"',
            "+staged content",
            '## Unstaged changes\n\n- M "app.py"\n- M "notes.txt" (pre-existing',
            "+print('unstaged')",
            "+user edit before the phase",
            '"new file.txt": file, 10 bytes',
            '".env": file, 20 bytes, possible secret: do not open',
            "points outside the workspace, do not follow",
        ):
            self.assertIn(expected, text)
        self.assertNotIn(SECRET, text)
        self.assertNotIn("brand new", text)
        self.assertNotIn(".ape-", text)
        self.assertNotIn("review-", text)
        self.assertNotIn("Write the plan", text)
        self.assertEqual(before, self.snapshot())

        ident = self.evidence_id(packet)
        self.helper("finish", packet, key, f"Evidence: {ident}")
        self.assertFalse(packet.exists())
        self.assertEqual(other.read_text(), "another review\n")
        self.assertEqual(before, self.snapshot())
        self.helper("release", self.plan, token)

    def test_integration_uses_the_plan_base(self):
        self.phase_work()
        path, key = self.helper("evidence", self.plan, "--integration").splitlines()
        packet = Path(path)
        text = packet.read_text()
        self.assertIn(f"Base: {self.plan_base}", text)
        self.assertIn("Write the plan", text)
        self.helper("finish", packet, key, self.evidence_id(packet))
        old = self.write("plans/Old.md", "## Phase 1\n- [ ] Status\n")
        out = self.helper("evidence", old, "--integration", fail=True)
        self.assertIn("no base commit", out)
        self.assertEqual(self.packets(), [])

    def test_refuses_invalid_revisions_and_empty_evidence(self):
        self.git("checkout", "-q", "notes.txt")
        out = self.helper("evidence", self.plan, "--base", self.start, fail=True)
        self.assertIn("no changes since the base", out)
        self.phase_work()
        orphan = self.git("commit-tree", "HEAD^{tree}", "-m", "orphan").strip()
        for bad in ("no-such-rev", "--output=/tmp/x", orphan, "HEAD~99"):
            out = self.helper("evidence", self.plan, f"--base={bad}", fail=True)
            self.assertIn("invalid revision", out)
        args = ("evidence", self.plan, "--base", self.start)
        out = self.helper(*args, "--protected", "../x", fail=True)
        self.assertIn("inside the repository", out)
        self.assertEqual(self.packets(), [])
        self.assertFalse((self.repo / ".ape").exists())

    def test_refuses_unsafe_destinations(self):
        self.phase_work()
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        (self.repo / ".ape").symlink_to(elsewhere)
        out = self.helper("evidence", self.plan, "--base", self.start, fail=True)
        self.assertIn("unsafe evidence destination", out)
        self.assertEqual(list(elsewhere.iterdir()), [])
        (self.repo / ".ape").unlink()
        (self.repo / ".ape/reviews").mkdir(parents=True)
        (self.repo / ".ape/reviews").chmod(0o777)
        out = self.helper("evidence", self.plan, "--base", self.start, fail=True)
        self.assertIn("unsafe evidence destination", out)
        self.assertEqual(self.packets(), [])

    def test_reject_review_time_drift(self):
        new = self.write("untracked.py", "before")
        for file in (new, self.repo / "app.py"):
            packet, key = self.helper(
                "evidence", self.plan, "--integration"
            ).splitlines()
            ident = self.evidence_id(Path(packet))
            file.write_text("after!")
            out = self.helper("finish", packet, key, ident, fail=True)
            self.assertIn("changed during review", out)
            self.assertFalse(Path(packet).exists())

    def test_integration_requires_a_commit_hash(self):
        for base in ("HEAD", "main"):
            self.plan.write_text(f"- **Base commit:** {base}\n")
            out = self.helper("evidence", self.plan, "--integration", fail=True)
            self.assertIn("commit hash", out)

    def test_hidden_edits_and_moving_ref(self):
        self.git("branch", "deadbeef", "HEAD")
        self.plan.write_text("- **Base commit:** deadbeef\n")
        out = self.helper("evidence", self.plan, "--integration", fail=True)
        self.assertIn("commit hash", out)
        self.git("update-index", "--assume-unchanged", "app.py")
        self.write("app.py", "hidden")
        out = self.helper("evidence", self.plan, "--base", self.start, fail=True)
        self.assertIn("assume-unchanged", out)

    def test_ignored_plan_drift_and_ordinary_text(self):
        self.write(".gitignore", "ignored.md\n")
        plan = self.write("ignored.md", "Original")
        self.write("notes.txt", "Subproject commit example\n")
        packet, key = self.helper("evidence", plan, "--base", self.start).splitlines()
        ident = self.evidence_id(Path(packet))
        plan.write_text("Changed")
        out = self.helper("finish", packet, key, ident, fail=True)
        self.assertIn("changed during review", out)

    def test_reject_hidden_submodule(self):
        self.git("config", "diff.ignoreSubmodules", "all")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.start},vendor")
        out = self.helper("evidence", self.plan, "--integration", fail=True)
        self.assertIn("submodule", out)

    def test_reject_staged_binary_placeholder(self):
        self.write(".gitattributes", "app.py -diff\n")
        self.write("app.py", "staged content\n")
        self.git("add", "app.py")
        self.write("app.py", "different working copy\n")
        out = self.helper("evidence", self.plan, "--base", self.start, fail=True)
        self.assertIn("staged changes include binary content", out)
        self.assertEqual(self.packets(), [])

    def test_symlinks_renames_and_lock_names(self):
        self.git("mv", "app.py", "renamed.py")
        self.write(".ape-dependencies.lock", "belongs to project")
        self.write(".envrc", SECRET)
        (self.repo / "config").symlink_to(".envrc")
        (self.repo / ".ape").mkdir()
        (self.repo / ".ape").chmod(0o775)
        args = ("evidence", self.plan, "--base", self.start)
        name, key = self.helper(*args).splitlines()
        packet = Path(name)
        text = packet.read_text()
        self.assertIn('R100 "app.py" -> "renamed.py"', text)
        self.assertIn(".ape-dependencies.lock", text)
        self.assertIn('symlink to ".envrc", do not follow, possible secret', text)
        self.assertNotIn(SECRET, text)
        self.helper(
            "finish", packet.relative_to(self.repo), key, self.evidence_id(packet)
        )
        (self.repo / "loop").symlink_to("loop")
        self.assertIn("cannot inspect", self.helper(*args, fail=True))

    def test_reject_drift_and_incomplete_git_output(self):
        import native

        with (
            patch("native.collect", side_effect=[b"old", b"new"]),
            self.assertRaisesRegex(ValueError, "working tree changed"),
        ):
            native.evidence(self.repo, self.plan, self.start, [])
        warning = subprocess.CompletedProcess([], 0, b"partial", b"warning: denied")
        with (
            patch("native.read_git", return_value=warning),
            self.assertRaisesRegex(ValueError, "incomplete evidence"),
        ):
            native.evidence_git(self.repo, "ls-files")

    def test_never_remove_a_file_we_did_not_create(self):
        import native

        other = self.write(".ape/reviews/review-0123456789abcdef.md", "other data")
        with (
            patch("native.secrets.token_hex", return_value="0123456789abcdef"),
            self.assertRaises(FileExistsError),
        ):
            native.evidence(self.repo, self.plan, self.start, [])
        self.assertEqual(other.read_text(), "other data")
        self.helper("finish", other, "bad", fail=True)
        self.assertEqual(other.read_text(), "other data")

    def test_finish_removes_only_its_packet_and_requires_the_id(self):
        self.phase_work()
        args = ("evidence", self.plan, "--base", self.start)
        for reported in ("", "Evidence: 000000000000"):
            path, key = self.helper(*args).splitlines()
            packet = Path(path)
            self.helper("finish", packet, "wrong-key", reported, fail=True)
            self.assertTrue(packet.exists())
            out = self.helper("finish", packet, key, reported, fail=True)
            self.assertIn("review incomplete", out)
            self.assertFalse(packet.exists())
        for name in ("app.py", ".ape/reviews/../../app.py", "notes.txt"):
            (self.repo / ".ape/reviews").mkdir(parents=True, exist_ok=True)
            self.helper("finish", self.repo / name, "x", fail=True)
            self.assertTrue((self.repo / name.split("/")[-1]).exists())
        link = self.repo / ".ape/reviews/review-0123456789abcdef.md"
        link.symlink_to(self.repo / "app.py")
        self.helper("finish", link, "x", fail=True)
        self.assertTrue((self.repo / "app.py").exists())

    def fake_codex(self, kind):
        path = self.bin / "codex"
        path.write_text(FAKE_CODEX[kind])
        path.chmod(0o755)

    def test_check_inputs_follow_relevant_worktree_and_index(self):
        self.write("case.py", "one")
        args = ("inputs", "app.py", "case.py")
        initial = self.helper(*args)
        self.write("other.py", "unrelated")
        self.assertEqual(initial, self.helper("inputs", "case.py", "app.py"))
        self.write("case.py", "two")
        self.assertNotEqual(initial, self.helper(*args))
        self.write("case.py", "one")
        self.write("app.py", "new")
        changed = self.helper(*args)
        self.assertNotEqual(initial, changed)
        self.git("add", "app.py")
        self.assertNotEqual(changed, self.helper(*args))
        self.write(".env", SECRET)
        (self.repo / "link").symlink_to("app.py")
        for unsafe in (".env", "link", "../outside", "plans", "missing"):
            self.assertNotIn(SECRET, self.helper("inputs", unsafe, fail=True))

    def test_protected_plan_requires_approved_excerpt_before_launch(self):
        args = ("--base", self.start, "--protected", "plans")
        issue = self.helper("review", self.plan, "model", "high", *args, fail=True)
        self.assertIn("--criteria", issue)
        self.assertEqual(self.packets(), [])
        name, key = self.helper(
            "evidence", self.plan, *args, "--criteria", "Reject expired sessions."
        ).splitlines()
        packet = Path(name)
        self.assertIn("Do not open the protected plan", packet.read_text())
        self.assertIn("Reject expired sessions.", packet.read_text())
        self.helper("finish", packet, key, self.evidence_id(packet))
        self.assertEqual(self.packets(), [])

    def test_one_codex_reviewer_and_bounded_failure(self):
        self.fake_codex("success")
        client = self.bin / "codex"
        client.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/args"\n'
            'cat >/dev/null\nprintf "%010000d" 1 >&2\necho "failure details" >&2\nexit 17\n'
        )
        result = subprocess.run(
            [
                sys.executable,
                self.scripts / "native.py",
                "review",
                self.plan,
                "model",
                "high",
                "--base",
                self.start,
            ],
            cwd=self.repo,
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            input="",
        )
        self.assertEqual(result.returncode, 17)
        self.assertIn("failure details", result.stderr)
        self.assertLess(len(result.stderr), 4300)
        self.assertIn(
            "--no-subagents\n--disable\nmulti_agent_v2\n--sandbox\nread-only",
            (self.tmp / "home/args").read_text(),
        )
        self.assertEqual(self.packets(), [])

    def test_codex_review_outcomes(self):
        self.phase_work()
        before = self.snapshot()
        args = ("review", self.plan, "model", "high", "--base", self.start)
        for kind, fail in (
            ("success", False),
            ("unconfirmed", True),
            ("id-only", True),
            ("partial", True),
            ("second-line", True),
            ("incomplete", True),
            ("empty", True),
            ("failed", True),
        ):
            with self.subTest(kind):
                self.fake_codex(kind)
                out = self.helper(*args, fail=fail, stdin="Phase 1 brief")
                if fail:
                    self.assertIn("review failed", out)
                else:
                    self.assertIn("Evidence: ", out)
                self.assertEqual(self.packets(), [])
                self.assertEqual(before, self.snapshot())
        (self.bin / "codex").unlink()
        self.assertIn("codex", self.helper(*args, fail=True))
        self.helper("review", self.plan, "model", "high", "--base", "bad", fail=True)
        self.assertEqual(self.packets(), [])

    def test_legacy_review_command(self):
        self.fake_codex("success")
        old = self.write("old.md", "## Phase 1\n- [ ] Status\n")
        self.assertIn("No findings.", self.helper("review", old, "model", "high"))
        self.assertIn("Evidence: ", self.helper("review", self.plan, "model", "high"))
        self.helper(
            "review", old, "model", "high", "--protected", "notes.txt", fail=True
        )
        self.fake_codex("empty")
        out = self.helper("review", self.plan, "model", "high", fail=True)
        self.assertIn("no output", out)

    def test_ape_review_accepts_evidence_options(self):
        self.phase_work()
        self.fake_codex("success")
        command = [sys.executable, ROOT / "cli/main.py", "review", self.plan]
        result = subprocess.run(
            [*command, "--integration"],
            stdin=subprocess.DEVNULL,
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Evidence: ", result.stdout)
        self.assertEqual(self.packets(), [])


class Prompts(unittest.TestCase):
    def test_reviews_use_evidence_packets(self):
        for client, roles in DEFAULTS.items():
            files = render(client, roles)
            for action in ("execute", "run") if client == "claude" else ("execute",):
                (text,) = [
                    v
                    for k, v in files.items()
                    if k.endswith((f"{action}-plan/SKILL.md", "/EXECUTE.md"))
                    and "/ape" in k
                ]
                for rule in ("--integration", "--protected", "--base"):
                    self.assertIn(rule, text)
                command = "review" if client == "codex" else "finish"
                self.assertRegex(text, rf'native.py" {command} "')
        reviewer = (ROOT / "core/reviewer.md").read_text()
        self.assertIn("Checks requested:", reviewer)
        self.assertIn("Evidence: <ID>", reviewer)


if __name__ == "__main__":
    unittest.main()
