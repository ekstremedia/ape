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
CODEX_POLICY = "policy:\n  allow_implicit_invocation: false\n"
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
    if client == "codex" and role.endswith("implementer"):
        prompt += "\n" + (ADAPTERS[client] / "wait.md").read_text().strip()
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


def skill(client, action, roles, helper, *, execute_skill):
    adapter = ADAPTERS[client]
    model, effort = roles["planner" if action == "plan" else "orchestrator"]
    claude = client == "claude"
    name = SKILL_PREFIX[client] + SHORTCUTS[action]
    description = DESCRIPTIONS[action]
    if not claude:
        host = "Codex" if client == "codex" else "Antigravity"
        description += f" {host} only."
    # Antigravity also discovers Codex's .agents/skills at both scopes.
    header = f"name: {name}\ndescription: {description}\ndisable-model-invocation: true"
    if claude:
        header += f"\nmodel: {model}\neffort: {effort}"
        if action == "run":
            header += "\ncontext: fork\nagent: ape-orchestrator\nbackground: false"
    content = (adapter / f"{action}.md").read_text().strip()
    content = content.replace("{{execute_skill}}", execute_skill)
    if client == "codex" and action != "run":
        names = ["researcher"]
        packets = []
        worker = read("worker")
        if action == "execute":
            content = content.replace(
                "{{wait}}", (adapter / "wait.md").read_text().strip()
            )
            content = content.replace(
                "{{preflight}}", helper.replace("native.py", "preflight.py")
            )
            names = [
                "quick-implementer",
                "implementer",
                "senior-implementer",
                "advisor",
            ]
            packets.append(
                "Give all implementers the wait instructions and this brief.\n" + worker
            )
        for role in names:
            instructions = body(role).removeprefix(worker).strip()
            title = f"ape-{role} ({', '.join(roles[role])})"
            packets.append(f"{title} — {instructions}" if instructions else title)
        content = content.replace("{{workers}}", "\n\n".join(packets))
    if action == "plan":
        content += "\n\n" + read("planning").replace(
            "{{template}}", read("plan-template")
        )
    elif action == "execute" or claude:
        if action == "run":
            content += "\n\n" + (adapter / "execute.md").read_text().strip()
        if claude:
            content += "\n\nRun: $ARGUMENTS"
        execution = read("execution").replace("{{review}}", read("review"))
        execution = execution.replace("{{checks}}", read("checks"))
        content += "\n\n" + execution.replace("{{recovery}}", read("recovery"))
    if "<skill-dir>" in helper and action == "execute":
        content = (
            "Replace <skill-dir> with the absolute directory of this SKILL.md. Run from the repository root.\n\n"
            + content
        )
    content = content.replace("{{helper}}", helper).replace(
        "{{reviewer}}", " ".join(roles["reviewer"])
    )
    content = content.replace("{{model}}", model).replace("{{effort}}", effort)
    content = content.replace("{{executor}}", " at ".join(roles["orchestrator"]))
    if client == "agy":
        for role in roles:
            content = content.replace("ape-" + role, "ape-agy-" + role)
    if not claude:
        content = (
            f"Outside {host}, stop and request the correct Ape adapter.\n\n" + content
        )
    return f"---\n{header}\n---\n\n{content}\n"


def shortcut(client, action, source, *, shared, global_install=False):
    name = SHORTCUTS[action]
    if not shared:
        # Claude needs the original model, effort and fork frontmatter.
        return source.replace(
            f"name: {SKILL_PREFIX[client]}{name}\n", f"name: {name}\n", 1
        )
    # Antigravity also scans ~/.agents, below its own global config.
    codex = "~/.agents/skills/" if global_install else ".agents/skills/"
    agy = "~/.gemini/config/skills/" if global_install else codex
    procedure = "EXECUTE.md" if action == "execute" else "SKILL.md"
    agy_file = "SKILL.md" if global_install else procedure
    return f"""---
name: {name}
description: {DESCRIPTIONS[action]}
disable-model-invocation: true
---

Read the skill for the current client. Resolve project paths from the repository root.
In Codex use `{codex}ape-{name}/{procedure}`. In Antigravity use
`{agy}ape-agy-{name}/{agy_file}`. Apply its full procedure to the original
arguments. During an upgrade, if the file is missing, try the same client's
previous filename (try SKILL.md in this folder, then in "{action}/" instead
of "{name}/"). If that is missing, stop
and report the missing adapter. Do not delegate to another client.
"""


def render(client, roles, *, global_install=False, previous=()):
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
    # Keep supporting edited commands that refer to their original helpers.
    scripts = f"{prefix}execute-plan/scripts"
    helpers = {"native.py": (ROOT / "cli/native.py").read_text()}
    if client == "codex":
        helpers["preflight.py"] = (ADAPTERS[client] / "preflight.py").read_text()
        helpers["reviewer.md"] = read("reviewer") + "\n"
    for filename, body_text in helpers.items():
        files[f"{scripts}/{filename}"] = body_text
        original = f"{prefix}execute/scripts/{filename}"
        if original in previous:
            files[original] = body_text
    root = "$HOME/" if global_install else ""
    helper = f'python3 "{root}{scripts}/native.py"'
    # Both clients discover every SKILL.md in the shared tree.
    procedure = "EXECUTE.md" if directory == ".agents" else "SKILL.md"
    execute_skill = f"`{prefix}execute-plan/{procedure}` from the repository root"
    if global_install:
        execute_skill = f"`~/{prefix}execute-plan/{procedure}`"
    for action, name in SHORTCUTS.items():
        source = skill(client, action, roles, helper, execute_skill=execute_skill)
        if action == "plan" or (action == "run" and not claude):
            sigil = "$" if client == "codex" else "/"
            fallback = sigil + SKILL_PREFIX[client]
            source += f"\nIf the short execution command belongs to another workflow, use {fallback}execute-plan <path>.\n"
            if action == "plan":
                source += (
                    f"For a handoff command conflict, use {fallback}run-plan <path>.\n"
                )
        filename = procedure if action == "execute" else "SKILL.md"
        files[f"{prefix}{name}/{filename}"] = source
        # Preserve old commands only for users who had them installed.
        legacy = f"{prefix}{action}/SKILL.md"
        if legacy in previous and filename == "SKILL.md":
            files[legacy] = source.replace(
                f"name: {SKILL_PREFIX[client]}{name}\n",
                f"name: {SKILL_PREFIX[client]}{action}\n",
                1,
            )
        files[f"{directory}/skills/{name}/SKILL.md"] = shortcut(
            client,
            action,
            source,
            shared=directory == ".agents",
            global_install=global_install,
        )
    if claude:
        # Register one log module, including after an upgrade.
        folder = "run" if f"{prefix}run/hooks/register.ts" in previous else "run-plan"
        for item in (
            "hooks/hooks.json",
            "hooks/register.ts",
            ".claude-plugin/plugin.json",
        ):
            files[f"{prefix}{folder}/{item}"] = (ADAPTERS[client] / item).read_text()
    if directory == ".agents":
        for path in list(files):
            if path.endswith("/SKILL.md"):
                files[path.removesuffix("SKILL.md") + "agents/openai.yaml"] = (
                    CODEX_POLICY
                )
    return files
