"""Keep the terminal attached to the client. Lock only a single saved plan."""

import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

from render import SKILL_PREFIX, read
from terminal import heading, paint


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
            f"plan already claimed. If the previous session ended, run ape unlock {plan}"
        ) from None
    return token


def release(plan, token):
    path = lock_path(plan)
    if path.exists() and path.read_text() == token:
        path.unlink()


def command(client, pair, prompt):
    model, effort = pair
    if client == "claude":
        return ["claude", "--model", model, "--effort", effort, prompt]
    if client == "agy":
        return [
            "agy",
            "--model",
            model,
            "--effort",
            effort,
            "--prompt-interactive",
            prompt,
        ]
    return [
        "codex",
        "--model",
        model,
        "-c",
        f'model_reasoning_effort="{effort}"',
        prompt,
    ]


def review(plan, pair):
    model, effort = pair
    brief = "" if sys.stdin.isatty() else sys.stdin.read()
    prompt = f"{read('reviewer')}\nPlan: {plan}\n{brief}"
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


def foreground(argv, env, plan, monitor):
    if not monitor:
        return subprocess.call(argv, env=env)
    process = subprocess.Popen(argv, env=env)
    mtime = plan.stat().st_mtime_ns
    last = time.monotonic()
    try:
        while True:
            try:
                return process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                stamp = plan.stat().st_mtime_ns
                if stamp != mtime:
                    last, mtime = time.monotonic(), stamp
                elif time.monotonic() - last >= 1800:
                    print(
                        "ape: no checkpoint for 30 minutes. Inspect the active worker.",
                        file=sys.stderr,
                    )
                    last = time.monotonic()
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait()


def launch(args, client, roles, root):
    env = os.environ.copy()
    env["PATH"] = (
        str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get("PATH", "")
    )
    if client == "claude":
        env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] = "1"
    prefix = ("$" if client == "codex" else "/") + SKILL_PREFIX[client]
    planning = args.action == "plan"
    pair = roles["planner" if planning else "orchestrator"]
    print(
        heading(f"Requested {client}"),
        "·",
        paint(" / ".join(pair), "green"),
        flush=True,
    )
    if planning:
        if not re.fullmatch(r"[\w-]+", args.target):
            raise ValueError("use a simple name, e.g. RefreshTokens")
        prompt = f"{prefix}plan {args.target} {' '.join(args.goal)}"
        return subprocess.call(command(client, pair, prompt), env=env)

    plan = plan_path(args.target, root)
    token = claim(plan)
    try:
        mode = "interactive" if args.interactive else "autonomous"
        prompt = f"{prefix}execute {json.dumps(str(plan.relative_to(root)))} {mode} launcher-claim={token}"
        attempts = 3 if args.recover else 1
        for attempt in range(attempts):
            before = plan.read_bytes()
            result = foreground(command(client, pair, prompt), env, plan, args.recover)
            if not args.recover or result == 0:
                return result
            current = plan.read_text()
            if (
                result < 0
                or result in (126, 127, 130, 143)
                or before == current.encode()
                or not re.search(r"(?im)^- \[ \] Status", current)
                or re.search(r"(?im)^- \[ \] Status: blocked", current)
            ):
                return result
            if attempt + 1 < attempts:
                print(
                    paint("ape: restarting from changed checkpoint", "peach"),
                    flush=True,
                )
        return result
    finally:
        release(plan, token)
