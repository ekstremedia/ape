"""Check the published tree without making network requests."""

import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Documentation(unittest.TestCase):
    def test_site(self):
        docs = ROOT / "docs"
        for page in docs.glob("*.html"):
            for ref in re.findall(r'(?:href|src)="([^"]+)"', page.read_text()):
                parts = urlsplit(ref)
                if parts.scheme == "https":
                    continue
                target = docs / parts.path if parts.path else page
                if target.is_dir():
                    target /= "index.html"
                self.assertTrue(target.is_file(), ref)
                if parts.fragment:
                    self.assertIn(f'id="{parts.fragment}"', target.read_text())

    def test_common_install_before_client_examples(self):
        page = (ROOT / "docs/index.html").read_text()
        self.assertIn("<h1>Agent Plan and Execute</h1>", page)
        install, examples = page.split('aria-label="Choose a client"')
        self.assertIn("~/.ape/src/ape install", install)
        self.assertNotIn("--agent", install)
        for method in ("manual", "plugin", "cli"):
            self.assertIn(f'data-method="{method}"', install)
            self.assertIn(f'data-install="{method}"', install)
        self.assertIn("execute-plan plans/Login.md", examples)
        self.assertIn("make-plan Login", examples)

    def test_quick_start(self):
        readme = (ROOT / "README.md").read_text()
        self.assertLess(len(readme.split()), 500)
        for link in re.findall(r"\]\(([^)]+)\)", readme):
            if not link.startswith("https://"):
                self.assertTrue((ROOT / link).is_file(), link)
