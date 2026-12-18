"""Own individual files. Refuse collisions and preserve edited agents."""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from agy_client import check_models
from render import render


def digest(content):
    return hashlib.sha256(content.encode()).hexdigest()


def manifest(base, client):
    return base / f".ape/{client}.json"


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
    os.replace(tmp.name, path)


def changes(base, client, roles, action):
    record = manifest(base, client)
    if record.is_symlink():
        raise ValueError(f"unsafe manifest: {record}")
    owned = json.loads(record.read_text()) if record.exists() else {}
    if not isinstance(owned, dict) or not all(
        isinstance(v, str) and len(v) == 64 for v in owned.values()
    ):
        raise ValueError(f"invalid installation record: {record}")
    files = render(client, roles, global_install=base == Path.home())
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
            print(f"Keep local edits: {path}")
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
    if action == "doctor":
        if not shutil.which(client):
            problems.append(f"{client} is not on PATH")
        if not record.exists():
            problems.append(f"{client} missing installation record")
    if problems:
        raise ValueError("\n".join(problems))
    if removing and record.exists():
        ops.append((record, None))
    elif not removing and updated != owned:
        ops.append((record, json.dumps(updated, sort_keys=True, indent=2) + "\n"))
    return ops


def manage(base, clients, roles, action):
    if (base / ".ape").is_symlink():
        raise ValueError("refusing a symlinked .ape directory")
    ops = []
    for client in clients:
        ops.extend(changes(base, client, roles[client], action))
    if action == "doctor":
        if "agy" in clients:
            check_models(roles["agy"])
        print(
            "OK: native files and executables match. Run a live check for model access."
        )
        return
    for path, contents in ops:
        if contents is None:
            path.unlink()
        else:
            atomic(path, contents)
    print(f"{action}: {len(ops)} files changed in {base}")
