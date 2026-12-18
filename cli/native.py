"""Standalone helper installed with execution skills. Standard library only."""

import argparse
import hashlib
import os
import secrets
import subprocess
import sys
from pathlib import Path


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return Path(result.stdout.strip()).resolve()


def plan_path(name, root):
    plan = Path(name).resolve(strict=True)
    if not plan.is_relative_to(root) or plan.suffix != ".md" or not plan.is_file():
        raise ValueError("expected a Markdown plan inside this repository")
    return plan


def lock_path(plan):
    key = hashlib.sha256(os.fsencode(plan)).hexdigest()
    return plan.parent / (".ape-" + key + ".lock")


def claim(plan):
    path = lock_path(plan)
    token = secrets.token_hex(12)
    try:
        with path.open("x") as file:
            file.write(token)
    except FileExistsError:
        raise ValueError(
            f"plan already claimed. Check the active session before clearing {path}"
        ) from None
    return token


def release(plan, token):
    path = lock_path(plan)
    if path.exists() and path.read_text() == token:
        path.unlink()


def review(plan, pair, instructions):
    model, effort = pair
    brief = "" if sys.stdin.isatty() else sys.stdin.read()
    prompt = f"{instructions}\nPlan: {plan}\n{brief}"
    return subprocess.run(
        [
            "codex",
            "exec",
            "--sandbox",
            "read-only",
            "--model",
            model,
            "-c",
            f'model_reasoning_effort="{effort}"',
            "-",
        ],
        check=False,
        input=prompt,
        text=True,
    ).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("claim", "release", "review"):
        sub = actions.add_parser(action)
        sub.add_argument("plan")
        if action == "release":
            sub.add_argument("token")
        if action == "review":
            sub.add_argument("model")
            sub.add_argument("effort")
    args = parser.parse_args()
    plan = plan_path(args.plan, git("rev-parse", "--show-toplevel"))
    if args.action == "claim":
        print(claim(plan))
    elif args.action == "release":
        release(plan, args.token)
    else:
        instructions = Path(__file__).with_name("reviewer.md").read_text()
        return review(plan, (args.model, args.effort), instructions)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
