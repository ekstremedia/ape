"""ape command line."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from install import manage, manifest
from render import ADAPTERS, DEFAULTS, ROOT, config, render
from session import claim, git, launch, lock_path, plan_path, release, review


def parser():
    top = argparse.ArgumentParser(prog="ape", description="Agent Plan and Execute")
    commands = top.add_subparsers(dest="action", required=True)
    for action in ("install", "update", "refresh", "doctor", "uninstall"):
        sub = commands.add_parser(action)
        sub.add_argument("--local", action="store_true", help="target this Git project")
        sub.add_argument("--agent", choices=[*ADAPTERS, "both", "all"])
    for action in ("plan", "execute", "resume"):
        sub = commands.add_parser(action)
        sub.add_argument("target", metavar="NAME" if action == "plan" else "PLAN")
        sub.add_argument("--agent", choices=ADAPTERS)
        if action == "plan":
            sub.add_argument("goal", nargs="+")
        else:
            sub.add_argument(
                "--interactive", action="store_true", help="ask about design decisions"
            )
            sub.add_argument(
                "--recover",
                action="store_true",
                help="retry at most twice after progress",
            )
    for action in ("claim", "release", "unlock", "review"):
        sub = commands.add_parser(action)
        sub.add_argument("target", metavar="PLAN")
        if action == "release":
            sub.add_argument("token")
    commands.add_parser("build", help="preview default native files in dist/")
    commands.add_parser("test", help="run offline checks")
    return top


def main():
    args = parser().parse_args()
    action = args.action
    if action == "test":
        return subprocess.call(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT
        )
    if action == "build":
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
            raise ValueError(f"another ape command is first on PATH: {other}")
        base = git("rev-parse", "--show-toplevel") if args.local else home
        if args.agent:
            clients = {"both": ["claude", "codex"], "all": list(ADAPTERS)}.get(
                args.agent, [args.agent]
            )
        else:
            clients = [c for c in ADAPTERS if manifest(base, c).exists()]
            if not clients:
                if action != "install":
                    raise ValueError("no installations in this scope")
                clients = [c for c in ADAPTERS if shutil.which(c)]
                if not clients:
                    raise ValueError(
                        "install Claude Code, Codex or agy, or select --agent"
                    )
        manage(
            base, clients, DEFAULTS if action == "uninstall" else config(base), action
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
            return review(plan, config(root)["codex"]["reviewer"])
        return 0
    if action != "plan":
        args.target = str(plan_path(args.target, root))
    os.chdir(root)
    installed = {
        c: root if manifest(root, c).exists() else home
        for c in ADAPTERS
        if manifest(root, c).exists() or manifest(home, c).exists()
    }
    client = args.agent or next(iter(installed), None)
    if client not in installed:
        raise ValueError("run ape install for the selected client first")
    roles = config(root)
    if installed[client] == home and roles[client] != config()[client]:
        raise ValueError(
            f"project overrides require ape install --local --agent {client}"
        )
    manage(installed[client], [client], roles, "doctor")
    return launch(args, client, roles[client], root)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(f"ape: {error}")
    except KeyboardInterrupt:
        sys.exit(130)
