"""ape command line."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import terminal
from install import manage, manifest, read_record
from native import (
    baseline,
    claim,
    evidence_options,
    git,
    lock_path,
    plan_path,
    release,
    review,
)
from render import ADAPTERS, DEFAULTS, ROOT, SKILL_PREFIX, config, read, render
from session import launch

GROUPS = {
    "Workflow": {
        "plan": "Research a change and save a Markdown plan",
        "execute": "Run a saved plan in a fresh session",
        "resume": "Continue from a checkpoint",
        "review": "Request a read-only Codex review",
    },
    "Setup": {
        "install": "Install skills and agents",
        "doctor": "Check client setup and configuration",
        "refresh": "Apply changes to role settings",
        "update": "Fetch the latest release and refresh installed files",
        "uninstall": "Remove unchanged managed files",
    },
    "Run locks": {
        "claim": "Lock a plan and print its token",
        "release": "Release a lock using its token",
        "unlock": "Clear a stale lock after a crash",
    },
    "Development": {
        "build": "Preview default native files in dist/",
        "test": "Run offline checks",
    },
}


class ApeParser(argparse.ArgumentParser):
    def format_help(self):
        if self.prog != "ape":
            return super().format_help()
        return terminal.reference(GROUPS)


def parser():
    top = ApeParser(prog="ape")
    commands = top.add_subparsers(dest="action", metavar="<command>")
    for group in GROUPS.values():
        for action, description in group.items():
            sub = commands.add_parser(action, description=description)
            configure(sub, action)
    return top


def configure(sub, action):
    if action in GROUPS["Setup"]:
        sub.add_argument("--local", action="store_true", help="target this Git project")
        sub.add_argument(
            "--agent",
            choices=[*ADAPTERS, "both", "all"],
            help="install only the selected client (default: all)"
            if action == "install"
            else "select a client, both for Claude and Codex, or all three",
        )
    elif action not in GROUPS["Development"]:
        sub.add_argument(
            "target",
            metavar="NAME" if action == "plan" else "PLAN",
            help="plan name without the .md extension"
            if action == "plan"
            else "path to a Markdown plan",
        )

    if action == "update":
        sub.add_argument(
            "--preview", action="store_true", help="use the latest passing main build"
        )
        mode = sub.add_mutually_exclusive_group()
        mode.add_argument(
            "--check",
            action="store_true",
            help="show the published version without installing",
        )
        mode.add_argument(
            "--offline", action="store_true", help="use this checkout without fetching"
        )
    if action in ("plan", "execute", "resume"):
        sub.add_argument("--agent", choices=ADAPTERS, help="choose a coding client")
    if action == "plan":
        sub.add_argument(
            "goal", nargs="+", metavar="GOAL", help="what you want to build or change"
        )
        sub.epilog = f"To create plans/Login.md, run {terminal.PLAN_EXAMPLE}"
    elif action in ("execute", "resume"):
        sub.add_argument(
            "--interactive", action="store_true", help="ask about design decisions"
        )
        sub.add_argument(
            "--recover", action="store_true", help="retry at most twice after progress"
        )
    elif action == "release":
        sub.add_argument("token", help="token from ape claim")
    elif action == "review":
        evidence_options(sub, required=False)


def installations(root):
    home = Path.home()
    found = {}
    for client in ADAPTERS:
        if root and manifest(root, client).is_file():
            found[client] = root
        elif manifest(home, client).is_file():
            found[client] = home
    return found


def execution_entry(client, base, root):
    """Select a verified shared skill without invoking a project override."""
    owned = read_record(base, client)
    sigil = "$" if client == "codex" else "/"
    alias = "execute-plan"
    fallback = SKILL_PREFIX[client] + alias
    for name in (alias, fallback):
        path = f".agents/skills/{name}/SKILL.md"
        if path in owned and (base == root or not os.path.lexists(root / path)):
            return sigil + name
    # Projects can shadow a global shortcut after installation.
    path = f".agents/skills/{fallback}/EXECUTE.md"
    if path not in owned:
        raise ValueError("execution command shadowed. Install ape locally")
    return f'Read "{base / path}" and execute its full procedure with arguments'


def main():
    args = parser().parse_args()
    action = args.action
    if action is None:
        try:
            project = git("rev-parse", "--show-toplevel")
        except (OSError, ValueError):
            project = None
        terminal.welcome(
            {
                c: "global" if path == Path.home() else "project"
                for c, path in installations(project).items()
            }
        )
        return 0
    if action == "test":
        return subprocess.call(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT
        )
    if action == "build":
        # Earlier builds published both shared adapters as extra skills.
        for client in ("codex", "agy"):
            folder = (
                ROOT / "dist/.agents/skills" / (SKILL_PREFIX[client] + "execute-plan")
            )
            for obsolete in ("SKILL.md", "agents/openai.yaml"):
                (folder / obsolete).unlink(missing_ok=True)
        for client, roles in DEFAULTS.items():
            for name, content in render(client, roles).items():
                path = ROOT / "dist" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
        return 0
    home = Path.home()
    if hasattr(args, "local"):
        other = shutil.which("ape")
        if (
            other
            and Path(other).resolve() != ROOT / "ape"
            and action in ("doctor", "install")
        ):
            print(
                terminal.paint("Warning:", "peach"),
                f"another ape command is first on PATH: {other}.",
                f"Use {ROOT / 'ape'} for maintenance.",
                file=sys.stderr,
            )
        base = git("rev-parse", "--show-toplevel") if args.local else home
        if action == "update" and args.check:
            from updates import upgrade

            upgrade(args.preview, True)
            return 0
        if args.agent:
            clients = {"both": ["claude", "codex"], "all": list(ADAPTERS)}.get(
                args.agent, [args.agent]
            )
        elif action == "install":
            clients = list(ADAPTERS)
        else:
            clients = [c for c in ADAPTERS if manifest(base, c).exists()]
            if not clients:
                raise ValueError("no installations in this scope")
        if action == "update":
            from updates import ensure_idle, upgrade

            if args.preview and args.offline:
                raise ValueError("--preview requires a network update")
            if args.agent and any(
                not manifest(base, client).exists() for client in clients
            ):
                raise ValueError("install the selected client before updating")
            try:
                project = git("rev-parse", "--show-toplevel")
            except ValueError:
                project = None
            ensure_idle(project)
            if not args.offline:
                upgrade(args.preview, False)
                # Run the newly downloaded renderer in a fresh interpreter.
                options = ["--local"] if args.local else []
                if args.agent:
                    options += ["--agent", args.agent]
                return subprocess.call(
                    [
                        sys.executable,
                        ROOT / "cli/main.py",
                        "update",
                        "--offline",
                        *options,
                    ]
                )
        manage(
            base,
            clients,
            DEFAULTS if action == "uninstall" else config(base),
            action,
            allow_missing=args.agent is None,
        )
        return 0
    root = git("rev-parse", "--show-toplevel")
    if action in ("claim", "release", "unlock", "review"):
        plan = plan_path(args.target, root)
        if action == "claim":
            print(claim(plan))
        elif action == "release":
            release(plan, args.token)
        elif action == "unlock":
            lock_path(plan).unlink()
        else:
            pair = config(root)["codex"]["reviewer"]
            base = baseline(plan, args)
            return review(
                plan, pair, read("reviewer"), base, args.protected, root, args.criteria
            )
        return 0
    if action != "plan":
        args.target = str(plan_path(args.target, root))
    os.chdir(root)
    installed = installations(root)
    client = args.agent or next((c for c in installed if shutil.which(c)), None)
    if installed and client is None:
        raise ValueError("no configured coding client on PATH")
    if client not in installed:
        raise ValueError("run ape install for the selected client first")
    # Opt in per shell. Limit automatic changes to the current project,
    # where we can check for both native and launcher claims.
    channel = os.environ.pop("APE_AUTO_UPDATE", "")
    if action == "plan" and channel and installed[client] == root:
        if channel not in {"stable", "preview"}:
            raise ValueError("APE_AUTO_UPDATE must be stable or preview")
        print(f"Checking {channel} updates before planning", flush=True)
        command = [sys.executable, ROOT / "cli/main.py"]
        flags = ["--preview"] if channel == "preview" else []
        code = subprocess.call([*command, "update", "--local", *flags])
        if code:
            return code
        return subprocess.call([*command, *sys.argv[1:]])
    roles = config(root)
    if installed[client] == home and roles[client] != config()[client]:
        raise ValueError(
            f"project overrides require ape install --local --agent {client}"
        )
    if client == "agy":
        print("Checking Antigravity models…", flush=True)
    manage(installed[client], [client], roles, "doctor")
    entry = None
    if action != "plan" and (
        client == "codex" or (client == "agy" and installed[client] == root)
    ):
        entry = execution_entry(client, installed[client], root)
    return launch(args, client, roles[client], root, entry=entry)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(terminal.paint("ape:", "red", bold=True, error=True) + f" {error}")
    except KeyboardInterrupt:
        sys.exit(130)
