"""Resolve configuration and render native files without touching the installation."""

import json
import re
import tomllib
from pathlib import Path

import agy_client

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core"
DEFAULTS = tomllib.loads((CORE / "roles.toml").read_text())
ADAPTERS = {
    "claude": ROOT / "adapters/claude-code",
    "codex": ROOT / "adapters/codex",
    "agy": ROOT / "adapters/agy",
}
SKILL_PREFIX = {"claude": "ape:", "codex": "ape-", "agy": "ape-agy-"}
SHORTCUTS = {"plan": "make-plan", "execute": "execute-plan", "run": "run-plan"}
DESCRIPTIONS = {
    "plan": "Research a change and save a portable ape plan.",
    "execute": "Execute or resume an ape plan with delegated workers.",
    "run": "Hand a saved ape plan to a fresh executor.",
    "researcher": "Find evidence for an ape planning question without edits.",
    "advisor": "Resolve an important technical choice within the plan.",
    "reviewer": "Review actual changes against an ape plan without edits.",
    "implementer": "Implement and verify one assigned phase.",
    "quick-implementer": "Apply an exact mechanical change.",
    "senior-implementer": "Implement a difficult phase or resolve repeated failures.",
    "orchestrator": "Delegate and verify phases of an ape plan.",
}


def config(base=None):
    roles = {key: dict(values) for key, values in DEFAULTS.items()}
    files = [Path.home() / ".ape/config.toml"]
    if base and base != Path.home():
        files.append(base / ".ape/config.toml")
    for path in files:
        if not path.exists():
            continue
        for client, entries in tomllib.loads(path.read_text()).items():
            if client not in roles or not isinstance(entries, dict):
                raise ValueError(f"{path}: expected a [claude], [codex] or [agy] table")
            for key, pair in entries.items():
                if (
                    key not in roles[client]
                    or not isinstance(pair, list)
                    or len(pair) != 2
                    or not all(
                        isinstance(v, str)
                        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]*", v)
                        for v in pair
                    )
                ):
                    raise ValueError(f"{path}: invalid {client}.{key} role")
                if client == "agy":
                    agy_client.validate(key, pair)
                roles[client][key] = pair
    return roles


def read(name):
    return (CORE / f"{name}.md").read_text().strip()


def body(role):
    if role in ("reviewer", "researcher"):
        return read(role)
    if role == "advisor":
        return (
            "Read only. Recommend a choice supported by the goal and constraints. "
            "Give the evidence, tradeoff and any decision reserved for the user."
        )
    if role == "orchestrator":
        return (
            "Follow the supplied ape execution procedure. Delegate all implementation."
        )
    worker = read("worker")
    if role == "quick-implementer":
        worker += (
            "\nRefuse changes involving design, security, migrations or unclear scope."
        )
    if role == "senior-implementer":
        worker += "\nCheck earlier attempts and assumptions before choosing a different approach."
    return worker


def agent(client, role, pair):
    model, effort = pair
    name = f"ape-{role}"
    desc = DESCRIPTIONS[role]
    prompt = body(role)
    if client == "agy":
        return agy_client.agent(role, pair, desc, prompt)
    if client == "codex":
        fields = {
            "name": name,
            "description": desc,
            "model": model,
            "model_reasoning_effort": effort,
            "developer_instructions": prompt,
        }
        return "".join(
            f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in fields.items()
        )
    header = f"name: {name}\ndescription: {desc}\nmodel: {model}\neffort: {effort}"
    if role in ("researcher", "reviewer", "advisor"):
        header += "\npermissionMode: plan\ntools: Read, Glob, Grep"
    elif role == "orchestrator":
        header += "\ndisallowedTools: Write, NotebookEdit"
    else:
        header += "\ndisallowedTools: Agent, ListAgents, SendFeedback, ReportFindings"
        prompt += (
            "\nUse Edit and Write for code changes. Keep shell commands for checks."
        )
    return f"---\n{header}\n---\n\n{prompt}\n"


def skill(client, action, roles, helper):
    adapter = ADAPTERS[client]
    model, effort = roles["planner" if action == "plan" else "orchestrator"]
    claude = client == "claude"
    name = SKILL_PREFIX[client] + action
    header = f"name: {name}\ndescription: {DESCRIPTIONS[action]}"
    if claude:
        header += f"\ndisable-model-invocation: true\nmodel: {model}\neffort: {effort}"
        if action == "run":
            header += "\ncontext: fork\nagent: ape-orchestrator\nbackground: false"
    content = (adapter / f"{action}.md").read_text().strip()
    if client == "codex":
        names = (
            ["researcher"]
            if action == "plan"
            else ["quick-implementer", "implementer", "senior-implementer", "advisor"]
        )
        packets = "\n\n".join(
            f"ape-{role} ({', '.join(roles[role])}) — {body(role)}" for role in names
        )
        content = content.replace("{{workers}}", packets)
    if action == "plan":
        content += "\n\n" + read("planning").replace(
            "{{template}}", read("plan-template")
        )
    elif action == "execute" or claude:
        if action == "run":
            content += "\n\n" + (adapter / "execute.md").read_text().strip()
        if claude:
            content += "\n\nPlan and run instructions: $ARGUMENTS"
        execution = read("execution").replace("{{review}}", read("review"))
        content += "\n\n" + execution.replace("{{recovery}}", read("recovery"))
    content = content.replace("{{helper}}", helper).replace(
        "{{reviewer}}", " ".join(roles["reviewer"])
    )
    content = content.replace("{{model}}", model).replace("{{effort}}", effort)
    content = content.replace("{{executor}}", " at ".join(roles["orchestrator"]))
    if client == "agy":
        for role in roles:
            content = content.replace("ape-" + role, "ape-agy-" + role)
        header += " Use only with Antigravity."
    return f"---\n{header}\n---\n\n{content}\n"


def shortcut(client, action, source, *, shared):
    name = SHORTCUTS[action]
    if not shared:
        # Claude needs the original model, effort and fork frontmatter.
        return source.replace(
            f"name: {SKILL_PREFIX[client]}{action}\n", f"name: {name}\n", 1
        )
    # Local Codex and Antigravity skills share one directory. Resolve the
    # platform at invocation so either adapter can be removed independently.
    return f"""---
name: {name}
description: {DESCRIPTIONS[action]}
---

Read the sibling skill for the current client, relative to this SKILL.md.
In Codex use `../ape-{action}/SKILL.md`. In Antigravity use
`../ape-agy-{action}/SKILL.md`. Apply its full procedure to the original
arguments. If that file is missing, stop and report the missing adapter.
Do not delegate to another client.
"""


def render(client, roles, *, global_install=False):
    files = {}
    claude = client == "claude"
    agy_root = ".gemini/config" if global_install else ".agents"
    for role, pair in roles.items():
        if role == "planner" or (not claude and role == "orchestrator"):
            continue
        if client == "agy":
            files[f"{agy_root}/agents/ape-agy-{role}.md"] = agent(client, role, pair)
            continue
        directory, suffix = (".claude", "md") if claude else (".codex", "toml")
        files[f"{directory}/agents/ape-{role}.{suffix}"] = agent(client, role, pair)
    directory = {"claude": ".claude", "codex": ".agents", "agy": agy_root}[client]
    prefix = f"{directory}/skills/{SKILL_PREFIX[client]}"
    scripts = f"{prefix}execute/scripts"
    files[f"{scripts}/native.py"] = (ROOT / "cli/native.py").read_text()
    if client == "codex":
        files[f"{scripts}/reviewer.md"] = read("reviewer") + "\n"
    root = "$HOME/" if global_install else ""
    helper = f'python3 "{root}{scripts}/native.py"'
    for action, name in SHORTCUTS.items():
        source = skill(client, action, roles, helper)
        files[f"{prefix}{action}/SKILL.md"] = source
        files[f"{directory}/skills/{name}/SKILL.md"] = shortcut(
            client, action, source, shared=directory == ".agents" and not global_install
        )
    if claude:
        for item in (
            "hooks/hooks.json",
            "hooks/register.ts",
            ".claude-plugin/plugin.json",
        ):
            files[f"{prefix}run/{item}"] = (ADAPTERS[client] / item).read_text()
    return files
