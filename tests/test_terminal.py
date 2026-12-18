"""Exercise the welcome screen with simulated terminal capabilities."""

import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
import terminal


class Screen(io.StringIO):
    encoding = "utf-8"

    def isatty(self):
        return True


class Welcome(unittest.TestCase):
    def render(self, columns, **env):
        size = os.terminal_size((columns, 24))
        options = {"TERM": "xterm-256color", "NO_COLOR": "", "COLORTERM": "", **env}
        with (
            patch.dict(os.environ, options),
            patch("shutil.get_terminal_size", return_value=size),
            patch("shutil.which", return_value="/usr/bin/client"),
            patch("sys.stdout", new_callable=Screen) as output,
        ):
            terminal.welcome({"claude": "global", "codex": "project"})
            return output.getvalue()

    def test_mascot_and_frame(self):
        for width in (55, 68, 69, 80, 120):
            screen = self.render(width, COLORTERM="truecolor")
            self.assertIn("\x1b[38;2;", screen)
            self.assertIn("▀", screen)
            self.assertIn("ape doctor --local", terminal.plain(screen))
            lines = terminal.plain(screen).splitlines()
            frame = [s for s in lines if s.startswith((" ╭", " │", " ╰"))]
            self.assertEqual(len(frame), 10)
            self.assertEqual({len(s) for s in frame}, {min(width - 1, 72)})

    def test_command_colors_preserve_the_plain_examples(self):
        for width in (36, 80):
            screen = self.render(width)
            plain = self.render(width, NO_COLOR="1")
            self.assertEqual(
                terminal.plain(screen).split("Check setup", 1)[1],
                plain.split("Check setup", 1)[1],
            )
            for token, color in (
                ("plan", "blue"),
                ("/make-plan", "blue"),
                ("$make-plan", "blue"),
                ("execute", "teal"),
                ("/execute-plan", "teal"),
                ("$execute-plan", "teal"),
                ("resume", "mauve"),
                ("--help", "mauve"),
                ("--local", "mauve"),
                ("Login", "peach"),
                ("plans/Login.md", "peach"),
                ('"Add a login page"', "green"),
            ):
                index = terminal.PALETTE[color][1]
                self.assertIn(f"\x1b[38;5;{index}m{token}\x1b[0m", screen)

    def test_launcher_explains_the_example(self):
        for columns in (32, 36, 55, 65, 80):
            text = terminal.plain(self.render(columns))
            self.assertTrue(all(len(line) < columns for line in text.splitlines()))
            self.assertIn("Create plans/Login.md", text)
            self.assertIn("Start implementing the plan", text)
            self.assertIn("Pick up where you left off", text)
        self.assertIn('ape plan Login "Add a login page"', text)

    def test_compact_and_plain_output(self):
        narrow = self.render(36)
        self.assertIn("\x1b[38;5;", narrow)
        self.assertNotIn("▀", narrow)
        self.assertTrue(
            all(len(line) < 36 for line in terminal.plain(narrow).splitlines())
        )
        for screen in (self.render(80, NO_COLOR="1"), self.render(80, TERM="dumb")):
            self.assertNotIn("\x1b", screen)
            self.assertIn("/make-plan  /execute-plan", screen)
            self.assertIn("$make-plan  $execute-plan", screen)
            self.assertIn("ape --help", screen)
