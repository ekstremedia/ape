"""A small terminal view. No client launches, cursor movement or screen clearing."""

import os
import re
import shutil
import sys
import textwrap
from pathlib import Path

# Catppuccin Mocha with the nearest xterm palette entries.
PALETTE = {
    "lavender": ("b4befe", 147),
    "shadow": ("7287c7", 104),
    "ink": ("181825", 234),
    "rose": ("f5e0dc", 224),
    "text": ("cdd6f4", 189),
    "muted": ("a6adc8", 146),
    "edge": ("6c7086", 60),
    "blue": ("89b4fa", 111),
    "teal": ("94e2d5", 116),
    "mauve": ("cba6f7", 183),
    "green": ("a6e3a1", 151),
    "peach": ("fab387", 216),
    "red": ("f38ba8", 210),
}
PLAN_EXAMPLE = 'ape plan Login "Add a login page"'
CLIENTS = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity"}

# Half blocks give us square pixels. Each pair of rows occupies one terminal line.
FACE = (
    "                ",
    "     llllll     ",
    "   lltttlllll   ",
    "  lltlllllllss  ",
    "  llllllllllss  ",
    "  lliiilliiiss  ",
    "llllirriirrislll",
    "lsllirirririslsl",
    "lslsirirririslsl",
    "lllsirrrrrrislll",
    "  lssrriirrrss  ",
    "  lsrrrrrrirss  ",
    "   srriiiirss   ",
    "   ssrrrrrrss   ",
    "     ssssss     ",
    "                ",
)
PIXELS = {"l": "lavender", "t": "text", "s": "shadow", "r": "rose", "i": "ink"}


def enabled(stream):
    return stream.isatty() and os.getenv("TERM") != "dumb" and not os.getenv("NO_COLOR")


def pigment(name, background=False):
    rgb, index = PALETTE[name]
    code = 48 if background else 38
    if os.getenv("COLORTERM") in ("truecolor", "24bit"):
        r, g, b = bytes.fromhex(rgb)
        return f"{code};2;{r};{g};{b}"
    return f"{code};5;{index}"


def paint(value, name, *, bold=False, error=False):
    if not enabled(sys.stderr if error else sys.stdout):
        return value
    weight = "1;" if bold else ""
    return f"\033[{weight}{pigment(name)}m{value}\033[0m"


def pixel(top, bottom):
    if top == bottom == " ":
        return " "
    if " " in (top, bottom):
        return paint("▄" if top == " " else "▀", PIXELS[bottom if top == " " else top])
    if top == bottom:
        return f"\033[{pigment(PIXELS[top], True)}m \033[0m"
    return f"\033[{pigment(PIXELS[top])};{pigment(PIXELS[bottom], True)}m▀\033[0m"


def mascot():
    return [
        "".join(pixel(a, b) for a, b in zip(top, bottom, strict=True))
        for top, bottom in zip(FACE[::2], FACE[1::2], strict=True)
    ]


def edge(value):
    return paint(value, "edge")


def heading(title):
    return paint(title, "lavender", bold=True)


def command_label(command):
    """Highlight the displayed examples while preserving quotes and padding."""

    def highlight(match):
        token = match.group()
        if token == "ape":
            return heading(token)
        if token.startswith('"'):
            return paint(token, "green")
        if token.startswith(("--", "[")) or token == "resume":
            return paint(token, "mauve")
        if token in ("execute", "/execute-plan", "$execute-plan"):
            return paint(token, "teal")
        if token == "Login" or token.endswith(".md"):
            return paint(token, "peach")
        return paint(token, "blue")

    return re.sub(r'"[^"]*"|\S+', highlight, command)


def command_row(command, description, width):
    if len(command) + len(description) + 6 <= width:
        return f"  {command_label(command)}    {description}"
    wrapped = textwrap.fill(
        description, width, initial_indent="    ", subsequent_indent="    "
    )
    return "  " + command_label(command.rstrip()) + "\n" + wrapped


def plain(value):
    return re.sub(r"\x1b\[[0-9;]*m", "", value)


def welcome(scopes):
    width = max(20, min(72, shutil.get_terminal_size().columns - 1))
    art = enabled(sys.stdout) and sys.stdout.encoding.lower() == "utf-8" and width >= 54
    path = Path.cwd()
    if path.is_relative_to(Path.home()):
        path = Path("~") / path.relative_to(Path.home())
    # Restrict terminal control characters and keep the frame aligned.
    location = ascii(str(path))[1:-1]
    space = width - (25 if art else 2)
    if len(location) > space:
        location = "..." + location[-max(1, space - 3) :]

    rows = [heading("Agent Plan and Execute"), paint(location, "muted"), ""]
    for client, label in CLIENTS.items():
        status = scopes.get(client, "available")
        if not shutil.which(client):
            status = "CLI missing"
        color = {"available": "peach", "CLI missing": "muted"}.get(status, "green")
        dot = paint("● ", color) if art else ""
        flag = paint(f"  --agent {client}", "muted") if width >= 68 else ""
        rows.append(f"{dot}{label:14}{paint(status.ljust(12), color)}{flag}".rstrip())

    if art:
        print(
            "\n " + edge("╭─ ") + heading("ape") + edge(" " + "─" * (width - 9) + "╮")
        )
        for icon, row in zip(mascot(), ["", *rows, ""], strict=True):
            pad = width - 23 - len(plain(row))
            print(" " + edge("│") + "  " + icon + "  " + row + " " * pad + edge("│"))
        print(" " + edge("╰" + "─" * (width - 3) + "╯"))
    else:
        print("  " + heading("ape") + "  " + rows[0])
        for row in rows[1:]:
            print("  " + row if row else "")

    print()
    if not scopes:
        print(command_row("ape install", "Set up all three clients", width))
    else:
        local = " --local" if "project" in scopes.values() else ""
        print(command_row("ape doctor" + local, "Check setup", width))
    print()
    print(command_row("/make-plan  /execute-plan", "Claude Code · Antigravity", width))
    print(command_row("$make-plan  $execute-plan", "Codex", width))
    print()
    print("  " + heading("In your terminal (optional)"))
    hint = "Name your plan, then describe what to build."
    print(paint(textwrap.indent(textwrap.fill(hint, width - 2), "  "), "muted"))
    example = (
        PLAN_EXAMPLE if len(PLAN_EXAMPLE) + 2 <= width else 'ape plan Login "Add login"'
    )
    for command, description in (
        (example, "Create plans/Login.md"),
        ("ape execute plans/Login.md", "Start implementing the plan"),
        ("ape resume plans/Login.md", "Pick up where you left off"),
    ):
        print(command_row(command.ljust(len(example)), description, width))
    print()
    print(command_row("ape --help", "All commands", width))


def reference(groups):
    width = max(20, shutil.get_terminal_size().columns - 1)
    lines = [
        "\n  " + heading("ape") + "  Agent Plan and Execute",
        "  " + command_label("ape <command> [options]"),
    ]
    for title, commands in groups.items():
        lines.append("\n  " + heading(title))
        for name, description in commands.items():
            lines.append(command_row(f"ape {name}".ljust(14), description, width))
    lines.append("\n" + command_row("ape <command> --help", "Command options", width))
    return "\n".join(lines) + "\n"
