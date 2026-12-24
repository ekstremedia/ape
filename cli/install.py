"""Own individual files. Refuse collisions and preserve edited agents."""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from agy_client import check_models
from render import CODEX_POLICY, SHORTCUTS, SKILL_PREFIX, render
from terminal import paint


def digest(content):
    return hashlib.sha256(content.encode()).hexdigest()


def manifest(base, client):
    return base / f".ape/{client}.json"


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    os.replace(tmp.name, path)


def read_record(base, client):
    record = manifest(base, client)
    if record.is_symlink():
        raise ValueError(f"unsafe manifest: {record}")
    owned = json.loads(record.read_text()) if record.exists() else {}
    if not isinstance(owned, dict) or not all(
        isinstance(v, str) and len(v) == 64 for v in owned.values()
    ):
        raise ValueError(f"invalid installation record: {record}")
    return owned


def installed_hash(base, name):
    path = base / name
    if path.is_symlink() or path.resolve() != base.resolve() / name:
        raise ValueError(f"unsafe destination: {path}")
    return digest(path.read_text()) if path.exists() else None


def resolve_shortcuts(base, client, files, owned, shared, action, removing_peer):
    """Treat each shortcut and its invocation policy as one unit."""
    replacements = {}
    sigil = "$" if client == "codex" else "/"
    for name in [path for path in files if path.endswith("/SKILL.md")]:
        folder = Path(name).parent
        alias = folder.name
        policy = str(folder / "agents/openai.yaml")
        group = [name] + ([policy] if policy in files else [])
        if action == "uninstall":
            if not removing_peer:
                for item in group:
                    if item in shared:
                        del files[item]
            continue
        for item in group:
            # The other client may have already upgraded this shared file.
            if item in shared and (
                item not in owned or installed_hash(base, item) == shared[item]
            ):
                owned[item] = shared[item]
        shortcut = alias in SHORTCUTS.values()
        legacy = base / ".claude/commands" / (alias + ".md")
        conflict = name not in owned and (
            any(os.path.lexists(base / item) for item in group)
            or (client == "claude" and os.path.lexists(legacy))
        )
        edited = name in owned and installed_hash(base, name) not in (None, owned[name])
        foreign_policy = (
            policy in files and policy not in owned and os.path.lexists(base / policy)
        )
        if foreign_policy and name in owned:
            if action == "doctor":
                raise ValueError(f"unmanaged invocation policy: {base / policy}")
            print(paint("Check unmanaged invocation policy:", "peach"), base / policy)
            del files[policy]
        if edited and policy in files and not (base / policy).exists():
            del files[policy]
        if shortcut and (conflict or edited or foreign_policy):
            # An edited shared executor belongs to the user. Detach the
            # pair so doctor and the launcher can use the managed fallback.
            if conflict or (edited and name == ".agents/skills/execute-plan/SKILL.md"):
                for item in group:
                    files.pop(item, None)
            fallback = sigil + SKILL_PREFIX[client] + alias
            replacements[sigil + alias] = fallback
            print(
                paint("Keep existing command:", "peach"), sigil + alias, "→", fallback
            )
    for name, contents in files.items():
        if name.endswith("/SKILL.md"):
            for shortcut, fallback in replacements.items():
                contents = contents.replace(shortcut, fallback)
            files[name] = contents
    return sigil + "execute-plan" in replacements


def execution_entries(base, client, files, previous, fallback, action):
    """Expose only the entry point needed by this installation."""
    prefix = f".agents/skills/{SKILL_PREFIX[client]}"
    folder = prefix + "execute-plan/"
    if folder + "EXECUTE.md" not in files:
        return []
    if fallback and action != "uninstall":
        files[folder + "SKILL.md"] = files[folder + "EXECUTE.md"]
        files[folder + "agents/openai.yaml"] = CODEX_POLICY

    # Retire only specific obsolete files whose recorded digest still matches.
    # Never use arbitrary manifest keys as deletion targets.
    retired = []
    folders = [folder, prefix + "execute/"]
    if client == "codex":
        # Copies of Claude's skills keep their original names.
        folders += [f".agents/skills/ape:{name}/" for name in SHORTCUTS.values()]
    for directory in folders:
        for filename in ("SKILL.md", "agents/openai.yaml"):
            name = directory + filename
            if name in files:
                continue
            path = base / name
            if name in previous and installed_hash(base, name) == previous[name]:
                if action == "doctor":
                    raise ValueError(
                        f"obsolete entry: {path}. Run ape refresh in this scope"
                    )
                retired.append((path, None))
            elif filename == "SKILL.md" and os.path.lexists(path):
                print(
                    paint("Extra Ape skill:", "peach"),
                    path,
                    "— move it outside skills or disable this path in Codex, then restart.",
                )
    return retired


def changes(base, client, roles, action, clients):
    record = manifest(base, client)
    previous = read_record(base, client)
    owned = previous.copy()
    local = base != Path.home()
    files = render(client, roles, global_install=not local, previous=previous)
    peer = {"codex": "agy", "agy": "codex"}.get(client) if local else None
    shared = read_record(base, peer) if peer else {}

    fallback = resolve_shortcuts(
        base, client, files, owned, shared, action, peer in clients
    )
    ops = execution_entries(base, client, files, previous, fallback, action)
    updated = {}
    problems = []
    removing = action == "uninstall"
    for name, contents in files.items():
        path = base / name
        current = installed_hash(base, name)
        if current and name not in owned:
            if not removing:
                problems.append(f"unmanaged file: {path}")
            continue
        if current and current != owned[name]:
            print(paint("Keep local edits:", "peach"), path)
            if not removing:
                updated[name] = owned[name]
                if action == "doctor":
                    problems.append(f"customized: {path}")
            continue
        if removing:
            if current:
                ops.append((path, None))
        else:
            updated[name] = digest(contents)
            if current != updated[name]:
                ops.append((path, contents))
                if action == "doctor":
                    problems.append(f"missing or stale: {path}")
    if action == "doctor" and not record.exists():
        problems.append(f"{client} missing installation record")
    if problems:
        raise ValueError("\n".join(problems))
    if removing and record.exists():
        ops.append((record, None))
    elif not removing and updated != previous:
        ops.append((record, json.dumps(updated, sort_keys=True, indent=2) + "\n"))
    if shared and peer not in clients and not removing:
        # The peer must retain shared shortcuts if this client is removed first.
        synced = shared.copy()
        for alias in SHORTCUTS.values():
            prefix = f".agents/skills/{alias}/"
            skill = prefix + "SKILL.md"
            if skill in shared and skill in updated:
                for item in (skill, prefix + "agents/openai.yaml"):
                    if item in updated:
                        synced[item] = updated[item]
        if synced != shared:
            ops.append(
                (
                    manifest(base, peer),
                    json.dumps(synced, sort_keys=True, indent=2) + "\n",
                )
            )
    return ops


def manage(base, clients, roles, action, *, allow_missing=False):
    if (base / ".ape").is_symlink():
        raise ValueError("refusing a symlinked .ape directory")
    ops = []
    for client in clients:
        ops.extend(changes(base, client, roles[client], action, clients))
    ops = list(dict.fromkeys(ops))
    if action == "doctor":
        missing = [client for client in clients if not shutil.which(client)]
        if missing:
            message = f"{', '.join(missing)} not on PATH"
            if not allow_missing or len(missing) == len(clients):
                raise ValueError(message)
            print(paint("Skipped:", "peach"), message)
        if "agy" in clients and "agy" not in missing:
            check_models(roles["agy"])
        print(
            paint("OK:", "green", bold=True),
            "installed files match. Run a live check for model access.",
        )
        return
    for path, contents in ops:
        if contents is None:
            path.unlink()
        else:
            atomic(path, contents)
    print(
        paint(f"{action}:", "green", bold=True),
        ", ".join(clients),
        paint(f"({len(ops)} files changed in {base})", "muted"),
    )
