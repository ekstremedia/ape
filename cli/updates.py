"""Select published releases, then fast-forward a clean Ape checkout."""

import json
import re
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from render import ROOT

ORIGIN = "https://github.com/ekstremedia/ape.git"
API = "https://api.github.com/repos/ekstremedia/ape/releases"


def latest(preview):
    try:
        with urlopen(
            API + ("?per_page=100" if preview else "/latest"), timeout=12
        ) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        data = [] if preview else {}
    if preview:
        builds = [
            item["tag_name"]
            for item in data
            if item.get("prerelease")
            and not item.get("draft")
            and re.fullmatch(r"preview-[1-9][0-9]*", item.get("tag_name", ""))
        ]
        if builds:
            return max(builds, key=lambda tag: int(tag.split("-")[1]))
        raise ValueError("no preview published yet. Use ape refresh for this checkout")
    tag = data.get("tag_name", "")
    if (
        data.get("draft")
        or data.get("prerelease")
        or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)
    ):
        raise ValueError(
            "no stable release available. Use ape update --preview or ape refresh"
        )
    return tag


def repository(*args):
    result = subprocess.run(
        ["git", "-C", ROOT, *args], check=False, capture_output=True, text=True
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git update failed")
    return result.stdout.strip()


def ensure_idle(project):
    if not project:
        return
    result = subprocess.run(
        [
            "git",
            "-C",
            project,
            "ls-files",
            "--cached",
            "--others",
            "--",
            ".ape-*.lock",
            "*/.ape-*.lock",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode or result.stdout:
        raise ValueError("check active plan locks before updating this project")


def upgrade(preview, check):
    tag = latest(preview)
    print(f"Published version: {tag}", flush=True)
    if check:
        return
    if Path(repository("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise ValueError("update requires an Ape git clone")
    if repository("remote", "get-url", "origin").removesuffix(".git") not in {
        ORIGIN.removesuffix(".git"),
        "git@github.com:ekstremedia/ape",
    }:
        raise ValueError("use ape refresh for a custom checkout")
    if repository("branch", "--show-current") not in {"", "main"} or repository(
        "status", "--porcelain"
    ):
        raise ValueError(
            "update requires a clean main branch or detached release. Use ape refresh for local changes"
        )
    ref = f"refs/ape/releases/{tag}"
    repository(
        "fetch", "--no-tags", "--no-write-fetch-head", ORIGIN, f"refs/tags/{tag}:{ref}"
    )
    target = repository("rev-parse", "--verify", ref + "^{commit}")
    current = repository("rev-parse", "HEAD")
    if current != target:
        if repository("merge-base", current, target) != current:
            raise ValueError(
                "release is older or has diverged. Use a separate clone or ape refresh"
            )
        repository("merge", "--ff-only", target)
