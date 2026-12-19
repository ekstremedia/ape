"""Build release downloads from the same renderer used by ape install."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from render import CODEX_POLICY, DEFAULTS, ROOT, SHORTCUTS, render, shortcut, skill

REPO = "https://github.com/ekstremedia/ape"
AUTHOR = {"name": "ekstremedia", "url": "https://github.com/ekstremedia"}
DESCRIPTION = "Plan a change, run it in a fresh session and review the result. Resume from the same Markdown file across coding clients."


def encoded(data):
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def manual(clients):
    files = {}
    for scope in ("global", "local"):
        for client in clients:
            payload = render(client, DEFAULTS[client], global_install=scope == "global")
            for name, body in payload.items():
                path = f"{scope}/{name}"
                if files.setdefault(path, body) != body:
                    raise ValueError(f"conflicting adapters: {path}")
    return files


def plugin(client, version):
    roles = DEFAULTS[client]
    metadata = {
        "name": "ape",
        "version": version,
        "author": AUTHOR,
        "description": DESCRIPTION,
        "license": "MIT",
        "repository": REPO,
        "homepage": "https://ekstremedia.github.io/ape/",
    }
    files = {}
    if client == "claude":
        manifest = ".claude-plugin/plugin.json"
    else:
        manifest = "plugin.json"
        if client == "agy":
            metadata.update(displayName="Agent Plan and Execute", logo="assets/ape.svg")
            files["assets/ape.svg"] = (ROOT / "docs/ape.svg").read_text()
        else:
            metadata["$schema"] = (
                "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
            )
    files[manifest] = encoded(metadata)

    # Codex uses the worker instructions embedded in the skill when the
    # plugin host cannot register TOML agents. Keep the role files too.
    for path, body in render(client, roles, global_install=True).items():
        if "/hooks/" in path:
            files["hooks/" + Path(path).name] = body
        if "/agents/" in path and "/skills/" not in path:
            files["agents/" + Path(path).name] = body
        if "/scripts/" in path:
            files["skills/execute-plan/scripts/" + Path(path).name] = body
    for action, name in SHORTCUTS.items():
        if client == "claude":
            helper = (
                'python3 "${CLAUDE_PLUGIN_ROOT}/skills/execute-plan/scripts/native.py"'
            )
        else:
            helper = 'python3 "<skill-dir>/scripts/native.py"'
        source = skill(
            client,
            action,
            roles,
            helper,
            execute_skill="`../execute-plan/SKILL.md` relative to this skill directory",
        )
        body = shortcut(client, action, source, shared=False)
        if client == "claude":
            for role in roles:
                body = body.replace("ape-" + role, "ape:ape-" + role)
            for target in SHORTCUTS.values():
                body = body.replace("/" + target + " ", "/ape:" + target + " ")
        elif client == "codex":
            files[f"skills/{name}/agents/openai.yaml"] = CODEX_POLICY
        files[f"skills/{name}/SKILL.md"] = body

    if client == "codex":
        # Codex installs a local marketplace, not a bare plugin folder.
        files = {"plugins/ape/" + key: value for key, value in files.items()}
        files[".agents/plugins/marketplace.json"] = encoded(
            {
                "name": "ape",
                "plugins": [
                    {
                        "name": "ape",
                        "source": {"source": "local", "path": "./plugins/ape"},
                        "policy": {
                            "installation": "AVAILABLE",
                            "authentication": "ON_INSTALL",
                        },
                        "category": "Productivity",
                    }
                ],
            }
        )
    return files


def archive(path, files):
    with ZipFile(path, "w") as out:
        for name, body in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            out.writestr(info, body.encode(), compress_type=ZIP_DEFLATED)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(tag, directory):
    if re.fullmatch(r"v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", tag):
        version = tag[1:]
    elif re.fullmatch(r"preview-[1-9]\d*", tag):
        version = "0.0.0-preview." + tag.split("-")[1]
    else:
        raise ValueError("expected vMAJOR.MINOR.PATCH or preview-N")
    directory.mkdir(parents=True, exist_ok=True)
    hashes = {}
    common = {"LICENSE": (ROOT / "LICENSE").read_text(), "VERSION": tag + "\n"}
    for client in [*DEFAULTS, "all"]:
        name = f"ape-{client}.zip"
        payload = manual(DEFAULTS if client == "all" else [client])
        hashes[name] = archive(directory / name, common | payload)
    for client in DEFAULTS:
        name = f"ape-{client}-plugin.zip"
        hashes[name] = archive(directory / name, common | plugin(client, version))
    name = "ape-claude-plugin.zip"
    marketplace = encoded(
        {
            "name": "ape",
            "owner": AUTHOR,
            "description": DESCRIPTION,
            "plugins": [
                {
                    "name": "ape",
                    "version": version,
                    "description": DESCRIPTION,
                    "source": {
                        "source": "archive",
                        "url": f"{REPO}/releases/download/{tag}/{name}",
                        "sha256": hashes[name],
                    },
                }
            ],
        }
    )
    (directory / "marketplace.json").write_text(marketplace)
    hashes["marketplace.json"] = hashlib.sha256(marketplace.encode()).hexdigest()
    (directory / "SHA256SUMS").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items()))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    build(args.tag, args.directory)
