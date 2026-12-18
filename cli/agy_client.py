"""Antigravity uses model IDs for sessions and tiers for custom subagents."""

import subprocess

SESSIONS = ("planner", "orchestrator")
EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")


def validate(role, pair):
    model, effort = pair
    if role not in SESSIONS:
        if model not in ("inherit", "pro", "flash", "flash_lite") or effort != "native":
            raise ValueError(
                f"agy.{role}: use inherit, pro, flash or flash_lite with native effort"
            )
        return
    suffix = model.split("-")[-1]
    if effort not in EFFORTS or (suffix in EFFORTS and suffix != effort):
        raise ValueError(f"agy.{role}: invalid or mismatched effort for {model}")


def check_models(roles):
    try:
        result = subprocess.run(
            ["agy", "models"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(
            "agy models timed out. Check your connection and login."
        ) from exc
    available = {line.split()[0] for line in result.stdout.splitlines() if line.strip()}
    if result.returncode or not available:
        raise ValueError(
            "cannot list Antigravity models. Check agy login and agy models."
        )
    for role in SESSIONS:
        model = roles[role][0]
        if model not in available:
            raise ValueError(
                f"agy.{role}: {model} unavailable. Check agy models and refresh your configuration."
            )


def agent(role, pair, description, prompt):
    validate(role, pair)
    header = [
        "---",
        f"name: ape-agy-{role}",
        f"description: {description}",
        f"model: {pair[0]}",
        "mainAgent: false",
        "subagent: true",
    ]
    if role in ("reviewer", "researcher", "advisor"):
        header.extend(
            [
                "excludeDefaultComponents: true",
                "tools:",
                "  - read_file",
                "  - send_message",
            ]
        )
    return "\n".join(header + ["---", "", prompt, ""])
