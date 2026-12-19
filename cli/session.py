"""Keep the terminal attached to the client. Lock only a single saved plan."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from native import claim, plan_path, release
from render import SHORTCUTS, SKILL_PREFIX
from terminal import heading, paint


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


def launch(args, client, roles, root, *, use_shortcut=False):
    env = os.environ.copy()
    env["PATH"] = (
        str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get("PATH", "")
    )
    if client == "claude":
        env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] = "1"
    prefix = "$" if client == "codex" else "/"
    if not use_shortcut:
        prefix += SKILL_PREFIX[client]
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
        prompt = f"{prefix}{SHORTCUTS['plan']} {args.target} {' '.join(args.goal)}"
        return subprocess.call(command(client, pair, prompt), env=env)

    plan = plan_path(args.target, root)
    token = claim(plan)
    try:
        mode = "interactive" if args.interactive else "autonomous"
        prompt = f"{prefix}{SHORTCUTS['execute']} {json.dumps(str(plan.relative_to(root)))} {mode} launcher-claim={token}"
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
