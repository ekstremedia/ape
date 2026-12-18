"""Own individual files. Refuse collisions and preserve edited agents."""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from agy_client import check_models
from render import SHORTCUTS, SKILL_PREFIX, render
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


def resolve_shortcuts(base, client, files, owned, shared, action, removing_peer):
    """Keep existing commands and point handoffs at the available names."""
    replacements = {}
    sigil = "$" if client == "codex" else "/"
    for name in list(files):
        path = base / name
        alias = path.parent.name
        if path.name != "SKILL.md" or alias not in SHORTCUTS.values():
            continue
        if action == "uninstall":
            if name in shared and not removing_peer:
                del files[name]
            continue
        if name in shared:
            owned.setdefault(name, shared[name])
        legacy = base / ".claude/commands" / (alias + ".md")
        if name not in owned and (
            path.exists()
            or path.is_symlink()
            or (client == "claude" and legacy.exists())
        ):
            del files[name]
            command = next(key for key, value in SHORTCUTS.items() if value == alias)
            fallback = sigil + SKILL_PREFIX[client] + command
            replacements[sigil + alias] = fallback
            print(
                paint("Keep existing command:", "peach"), sigil + alias, "→", fallback
            )
    for name, contents in files.items():
        if name.endswith("/SKILL.md"):
            for shortcut, fallback in replacements.items():
                contents = contents.replace(shortcut, fallback)
            files[name] = contents


def changes(base, client, roles, action, clients):
    record = manifest(base, client)
    previous = read_record(base, client)
    owned = previous.copy()
    local = base != Path.home()
    files = render(client, roles, global_install=not local)
    peer = {"codex": "agy", "agy": "codex"}.get(client) if local else None
    shared = read_record(base, peer) if peer else {}

    resolve_shortcuts(base, client, files, owned, shared, action, peer in clients)
    updated = {}
    ops = []
    problems = []
    removing = action == "uninstall"
    for name, contents in files.items():
        path = base / name
        if path.is_symlink() or not path.resolve().is_relative_to(base.resolve()):
            raise ValueError(f"unsafe destination: {path}")
        current = digest(path.read_text()) if path.exists() else None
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
