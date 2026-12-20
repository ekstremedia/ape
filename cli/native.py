"""Standalone helper installed with execution skills. Standard library only."""

import argparse
import hashlib
import json
import os
import posixpath
import re
import secrets
import stat
import subprocess
import sys
import tempfile
from fnmatch import fnmatch
from pathlib import Path

PACKETS = Path(".ape/reviews")
# Evidence describes the change, never ape's own packets or plan locks.
HEX = "[0-9a-f]"
PATHS = (
    "--",
    ":(top,exclude,glob).ape/reviews/review-" + HEX * 16 + ".md",
    ":(top,exclude,glob)**/.ape-" + HEX * 64 + ".lock",
)
SECRET_NAMES = (
    ".env",
    ".envrc",
    "*.env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.keystore",
    "id_rsa*",
    "id_ecdsa*",
    "id_ed25519*",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "*credential*",
    "*secret*",
)
PATHSPEC_ENV = (
    "GIT_LITERAL_PATHSPECS",
    "GIT_GLOB_PATHSPECS",
    "GIT_NOGLOB_PATHSPECS",
    "GIT_ICASE_PATHSPECS",
)
DIFF = (
    "diff",
    "--no-color",
    "--no-ext-diff",
    "--no-textconv",
    "--find-renames",
    "--ignore-submodules=none",
    "--submodule=short",
)


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return Path(result.stdout.strip()).resolve()


def plan_path(name, root):
    plan = Path(name).resolve(strict=True)
    if not plan.is_relative_to(root) or plan.suffix != ".md" or not plan.is_file():
        raise ValueError("expected a Markdown plan inside this repository")
    return plan


def lock_path(plan):
    key = hashlib.sha256(os.fsencode(plan)).hexdigest()
    return plan.parent / (".ape-" + key + ".lock")


def claim(plan):
    path = lock_path(plan)
    token = secrets.token_hex(12)
    try:
        with path.open("x") as file:
            file.write(token)
    except FileExistsError:
        raise ValueError(
            f"plan already claimed. Check the active session before clearing {path}"
        ) from None
    return token


def release(plan, token):
    path = lock_path(plan)
    if path.exists() and path.read_text() == token:
        path.unlink()


def read_git(root, *args):
    """Run Git read-only: no index refresh, no pathspec overrides."""
    env = {k: v for k, v in os.environ.items() if k not in PATHSPEC_ENV}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["LC_ALL"] = "C"
    return subprocess.run(
        ["git", *args], cwd=root, env=env, capture_output=True, check=False
    )


def evidence_git(root, *args):
    result = read_git(root, *args)
    if result.returncode or result.stderr.strip():
        detail = result.stderr.decode(errors="replace").strip()
        raise ValueError(f"incomplete evidence: git {args[0]} failed: {detail}")
    return result.stdout


def check_inputs(root, names):
    """Identify explicit test inputs, including uncommitted and untracked files."""
    digest = hashlib.sha256()
    for name in sorted(set(protected_paths(names))):
        path = root / name
        if (
            path.resolve() != path
            or not path.is_file()
            or any(fnmatch(path.name.lower(), pattern) for pattern in SECRET_NAMES)
        ):
            raise ValueError(f"expected a safe regular input file: {name}")
        index = evidence_git(
            root, "ls-files", "--stage", "-z", "--", ":(literal)" + name
        )
        digest.update(os.fsencode(name) + b"\0" + index + b"\0")
        digest.update(str(path.stat().st_mode).encode() + b"\0")
        with path.open("rb") as file:
            content = hashlib.sha256()
            for block in iter(lambda: file.read(65536), b""):
                content.update(block)
        digest.update(content.digest())
    return digest.hexdigest()


def revision(root, name):
    result = None
    if name and not name.startswith("-"):
        spec = name + "^{commit}"
        result = read_git(root, "rev-parse", "--verify", "--quiet", spec)
    if result is None or result.returncode:
        raise ValueError(f"invalid revision: {name!r}")
    return result.stdout.decode().strip()


def plan_base(plan, required=True):
    pattern = r"(?m)^[ \t]*-[ \t]*\*\*Base commit:\*\*[ \t]*`?([^\s`]+)`?[ \t]*$"
    match = re.search(pattern, plan.read_text())
    if not match:
        if not required and "**Base commit:**" not in plan.read_text():
            return None
        raise ValueError("the plan records no base commit. Pass --base instead")
    commit = match.group(1)
    if not re.fullmatch("[0-9a-fA-F]{7,64}", commit):
        raise ValueError("the plan base must be a commit hash")
    return commit


def protected_paths(names):
    paths = []
    for name in names:
        clean = posixpath.normpath(name.replace(os.sep, "/")).rstrip("/")
        outside = clean in ("", ".", "..") or clean.startswith("../")
        if outside or posixpath.isabs(clean):
            raise ValueError(f"protected paths must be inside the repository: {name}")
        paths.append(clean)
    return paths


def label(path, protected):
    text = json.dumps(path, ensure_ascii=False)
    if any(path == p or path.startswith(p + "/") for p in protected):
        text += " (pre-existing: may include edits from before this work)"
    return text


def changed_files(raw, protected):
    fields = raw.split(b"\0")[:-1]
    lines, index = [], 0
    while index < len(fields):
        header = fields[index].decode().split()
        if len(header) != 5 or header[0].startswith("::"):
            raise ValueError("incomplete evidence: unexpected or unmerged Git entry")
        if "160000" in (header[0].lstrip(":"), header[1]):
            raise ValueError("incomplete evidence: review submodule changes separately")
        status = header[-1]
        count = 2 if status[:1] in ("R", "C") else 1
        names = [os.fsdecode(f) for f in fields[index + 1 : index + 1 + count]]
        index += 1 + count
        lines.append(f"- {status} " + " -> ".join(label(n, protected) for n in names))
    return lines


def inventory(root, raw, protected):
    lines = []
    for item in raw.split(b"\0")[:-1]:
        name = os.fsdecode(item)
        path = root / name.rstrip("/")
        try:
            info = path.lstat()
            target = os.readlink(path) if stat.S_ISLNK(info.st_mode) else None
        except OSError as error:
            raise ValueError(f"incomplete evidence: cannot inspect {name}") from error
        notes = []
        names = [path.name]
        if target is not None:
            notes.append("symlink to " + json.dumps(target, ensure_ascii=False))
            names.append(Path(target).name)
            try:
                resolved = path.resolve(strict=True)
            except (OSError, RuntimeError) as error:
                raise ValueError(
                    f"incomplete evidence: cannot inspect {name}"
                ) from error
            names.append(resolved.name)
            if not resolved.is_relative_to(root):
                notes.append("points outside the workspace")
            notes.append("do not follow")
        elif stat.S_ISDIR(info.st_mode):
            notes.append("nested directory: do not open")
        elif stat.S_ISREG(info.st_mode):
            notes.append(f"file, {info.st_size} bytes")
        else:
            notes.append("special file: do not open")
        if any(name == p or name.startswith(p + "/") for p in protected):
            notes.append("pre-existing: do not open")
        if any(fnmatch(n.lower(), p) for n in names for p in SECRET_NAMES):
            notes.append("possible secret: do not open")
        if stat.S_ISREG(info.st_mode):
            notes.append(
                f"snapshot {info.st_ino}-{info.st_mtime_ns}-{info.st_ctime_ns}"
            )
        lines.append(f"- {label(name.rstrip('/'), protected)}: {', '.join(notes)}")
    return lines


def collect(root, plan, base, protected, criteria=None):
    """Return the packet body, without its evidence ID. Refuse partial evidence."""
    try:
        head = revision(root, "HEAD")
    except ValueError:
        raise ValueError("invalid revision: HEAD has no commit to review") from None
    start = revision(root, base)
    if re.fullmatch("[0-9a-fA-F]{7,64}", base) and not start.startswith(base.lower()):
        raise ValueError("invalid revision: expected a commit hash, not a ref")
    index = evidence_git(root, "ls-files", "-v", "-z")
    if any(item[:1].islower() or item.startswith(b"S ") for item in index.split(b"\0")):
        raise ValueError(
            "incomplete evidence: index has assume-unchanged or skip-worktree paths"
        )
    if read_git(root, "merge-base", "--is-ancestor", start, head).returncode:
        raise ValueError(f"invalid revision: {base!r} is not an ancestor of HEAD")
    log = evidence_git(root, "log", "--no-color", "--format=%h %s", start + ".." + head)
    plan_hash = hashlib.sha256(plan_path(plan, root).read_bytes()).hexdigest()
    name = plan.relative_to(root).as_posix()
    excluded = any(name == p or name.startswith(p + "/") for p in protected)
    if (excluded or criteria is not None) and not (criteria or "").strip():
        raise ValueError(
            "provide --criteria with approved acceptance criteria for this gate"
        )
    inputs = [name, base, protected]
    scope = ""
    if criteria:
        inputs.append(criteria)
        rule = (
            "Do not open the protected plan."
            if excluded
            else "Read the assigned plan scope."
        )
        scope = (
            f"{rule} Approved criteria: {json.dumps(criteria, ensure_ascii=False)}\n"
        )

    parts = [
        "# Review evidence\n\n"
        f"Plan: {json.dumps(plan.relative_to(root).as_posix(), ensure_ascii=False)}\n"
        f"Snapshot inputs: {json.dumps(inputs)}\n"
        f"Plan SHA-256: {plan_hash}\n"
        f"{scope}"
        f"Reviewed revision: {head}\n"
        f"Base: {start} (given as {json.dumps(base)})\n"
        "Pre-existing paths from the starting record: "
        + (", ".join(json.dumps(p) for p in protected) or "none recorded")
        + "\n\nRead this file to its end, in parts if it is long. Diffs cover"
        " tracked files. Inspect only relevant, safe new files directly.\n",
        "\n## Commits since the base\n\n",
        log or b"None.\n",
    ]
    empty = not log
    sections = (
        ("Committed changes since the base", (start, head)),
        ("Staged changes", ("--cached",)),
        ("Unstaged changes", ()),
    )
    for title, extra in sections:
        names = evidence_git(root, *DIFF, "--raw", "-z", *extra, *PATHS)
        body = evidence_git(root, *DIFF, *extra, *PATHS)
        if re.search(rb"(?m)^Binary files .* differ$", body):
            raise ValueError(
                f"incomplete evidence: {title.lower()} include binary content"
            )
        if bool(names) != bool(body):
            raise ValueError(f"incomplete evidence: {title.lower()} disagree")
        empty = empty and not body
        files = changed_files(names, protected) or ["None."]
        parts += [f"\n## {title}\n\n", "\n".join(files) + "\n"]
        if body:
            parts += ["\n----- begin diff -----\n", body, "----- end diff -----\n"]
    raw = evidence_git(root, "ls-files", "-z", "--others", "--exclude-standard", *PATHS)
    files = inventory(root, raw, protected) or ["None."]
    parts += ["\n## Untracked files (not read by the helper)\n\n", "\n".join(files)]
    if empty and not raw:
        raise ValueError("incomplete evidence: no changes since the base")
    if revision(root, "HEAD") != head:
        raise ValueError("incomplete evidence: HEAD moved while collecting")
    return b"".join(
        p if isinstance(p, bytes) else p.encode("utf-8", "backslashreplace")
        for p in parts
    )


def packet_folder(root, create):
    path = root
    for part in PACKETS.parts:
        path = path / part
        try:
            info = path.lstat()
        except FileNotFoundError:
            if not create:
                raise ValueError(f"no evidence folder at {path}") from None
            path.mkdir(mode=0o700)
            info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or (
            path == root / PACKETS and info.st_mode & 0o022
        ):
            raise ValueError(f"unsafe evidence destination: {path}")
    return path


def packet_ids(path, body):
    # Keep the cleanup key separate from the ID returned by the reviewer.
    digest = hashlib.sha256(os.fsencode(path.name) + body).hexdigest()
    return digest[:16], digest[16:28]


def evidence(root, plan, base, protected, criteria=None):
    """Write a private packet for one review. Return its path and evidence ID."""
    protected = protected_paths(protected)
    body = collect(root, plan, base, protected, criteria)
    if body != collect(root, plan, base, protected, criteria):
        raise ValueError("incomplete evidence: working tree changed during collection")
    path = packet_folder(root, True) / f"review-{secrets.token_hex(8)}.md"
    key, ident = packet_ids(path, body)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(body + f"\n\nEvidence ID: {ident}\n".encode())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path, key, ident


def finish(root, name, key, reported):
    """Remove one packet and confirm the reviewer quoted its evidence ID."""
    path = Path(os.path.abspath(name))
    folder = packet_folder(root, False)
    if path.parent.resolve() != folder or not re.fullmatch(
        r"review-[0-9a-f]{16}\.md", path.name
    ):
        raise ValueError(f"not an evidence packet in {folder}: {name}")
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"unsafe evidence packet: {path}")
    body, marker, trailer = path.read_bytes().rpartition(b"\n\nEvidence ID: ")
    owner, ident = packet_ids(path, body)
    if owner != key:
        raise ValueError("cleanup key does not match this packet")
    if not marker or trailer != (ident + "\n").encode():
        raise ValueError("incomplete evidence: unrecognized or altered packet")
    path.unlink()
    if not reported.strip():
        raise ValueError("review incomplete: the reviewer reported no evidence ID")
    if reported.strip() not in (ident, "Evidence: " + ident):
        raise ValueError("review incomplete: the evidence ID does not match")
    inputs = body.split(b"\n", 4)[3].removeprefix(b"Snapshot inputs: ")
    plan, *options = json.loads(inputs)
    if body != collect(root, root / plan, *options):
        raise ValueError("review incomplete: working tree changed during review")


def review(plan, pair, instructions, base=None, protected=(), root=None, criteria=None):
    model, effort = pair
    brief = "" if sys.stdin.isatty() else sys.stdin.read()
    prompt = f"{instructions}\nPlan: {plan}\n"
    packet = ident = None
    try:
        if base is not None:
            packet, key, ident = evidence(root, plan, base, protected, criteria)
            prompt += f"Evidence packet: {packet}\n"
        # Codex streams tool activity to stderr. Keep diagnostics out of
        # Main's context unless the review fails.
        with tempfile.TemporaryFile() as log:
            result = subprocess.run(
                [
                    "codex",
                    "exec",
                    "--no-subagents",
                    "--disable",
                    "multi_agent_v2",
                    "--sandbox",
                    "read-only",
                    "--model",
                    model,
                    "-c",
                    f'model_reasoning_effort="{effort}"',
                    "-",
                ],
                check=False,
                input=prompt + brief,
                text=True,
                stdout=subprocess.PIPE,
                stderr=log,
            )
            log.seek(max(0, log.tell() - 4096))
            diagnostic = log.read().decode(errors="replace").strip()
    finally:
        if packet:
            finish(root, packet, key, ident)
    sys.stdout.write(result.stdout)
    sys.stdout.flush()
    if result.returncode:
        problem = f"codex exited with {result.returncode}"
    elif not result.stdout.strip():
        problem = "the reviewer returned no output"
    elif re.search(
        r"(?im)^[ \t]*(?:(?:no|\d+) findings?[.:][^\n]*)?\b(?:review (?:is )?incomplete|incomplete review)\b",
        result.stdout,
    ):
        problem = "incomplete review"
    elif not re.match(
        r"^(?:No findings\.|[0-9]+ findings?\b)", result.stdout.strip(), re.IGNORECASE
    ):
        problem = "missing review verdict"
    elif ident and result.stdout.rstrip().splitlines()[-1] != "Evidence: " + ident:
        problem = "the report does not confirm the evidence packet"
    else:
        return 0
    if diagnostic:
        print(diagnostic, file=sys.stderr)
    print(f"review failed: {problem}", file=sys.stderr)
    return result.returncode or 1


def evidence_options(sub, required):
    group = sub.add_mutually_exclusive_group(required=required)
    group.add_argument("--base", metavar="REV", help="phase starting revision")
    group.add_argument(
        "--integration", action="store_true", help="use the plan's base commit"
    )
    sub.add_argument("--criteria", help="approved acceptance criteria for this gate")
    sub.add_argument(
        "--protected",
        action="append",
        default=[],
        metavar="PATH",
        help="path that had edits before this work",
    )


def baseline(plan, args):
    if args.base is not None:
        return args.base
    return plan_base(
        plan,
        required=args.integration or bool(args.protected) or args.criteria is not None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("inputs").add_argument("files", nargs="+")
    for action in ("claim", "release", "review", "evidence", "finish"):
        sub = actions.add_parser(action)
        sub.add_argument("packet" if action == "finish" else "plan")
        if action == "release":
            sub.add_argument("token")
        if action == "review":
            sub.add_argument("model")
            sub.add_argument("effort")
        if action in ("review", "evidence"):
            evidence_options(sub, required=action == "evidence")
        if action == "finish":
            sub.add_argument("key")
            sub.add_argument("reported", nargs="?", default="", metavar="ID")
    args = parser.parse_args()
    root = git("rev-parse", "--show-toplevel")
    if args.action == "inputs":
        print(check_inputs(root, args.files))
        return 0
    if args.action == "finish":
        finish(root, args.packet, args.key, args.reported)
        print("Verified evidence:", args.reported.split()[-1])
        return 0
    plan = plan_path(args.plan, root)
    if args.action == "claim":
        print(claim(plan))
    elif args.action == "release":
        release(plan, args.token)
    elif args.action == "evidence":
        path, key, _ = evidence(
            root, plan, baseline(plan, args), args.protected, args.criteria
        )
        print(path, key, sep="\n")
    else:
        instructions = Path(__file__).with_name("reviewer.md").read_text()
        pair = (args.model, args.effort)
        base = baseline(plan, args)
        return review(
            plan, pair, instructions, base, args.protected, root, args.criteria
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
