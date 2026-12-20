"""Report only the current Codex turn's Main routing. Never print chat content."""

import json
import os
import re
import sys
from pathlib import Path


def selection():
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", thread):
        return None
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    paths = list((home / "sessions").glob(f"*/*/*/rollout-*-{thread}.jsonl"))
    if len(paths) != 1 or paths[0].is_symlink() or not paths[0].is_file():
        return None
    with paths[0].open("rb") as log:
        first = json.loads(log.readline())
        if first["type"] != "session_meta" or first["payload"]["id"] != thread:
            return None
        # Large sessions can span days. An absent current context is unknown.
        start = log.tell()
        end = log.seek(0, os.SEEK_END)
        log.seek(max(start, end - 4 * 1024 * 1024))
        if log.tell() != start:
            log.readline()
        turn = pair = None
        for line in log:
            row = json.loads(line)
            data = row["payload"]
            if row["type"] == "event_msg":
                if data["type"] == "task_started":
                    turn, pair = data["turn_id"], None
                elif data["type"] in ("turn_aborted", "task_complete"):
                    turn = pair = None
            elif row["type"] == "turn_context" and turn and turn == data["turn_id"]:
                pair = data.get("model"), data.get("effort")
        return pair


def main(model, effort):
    try:
        pair = selection()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pair = None
    print(f"Main expects {model} at {effort}.")
    actual, level = pair or (None, None)
    if pair:
        print(f"Codex turn_context: {actual or 'unknown'} at {level or 'unknown'}.")
    if (actual and model != actual) or (level and level != effort):
        print(
            f"Main mismatch. Restart with codex --model {model} -c 'model_reasoning_effort=\"{effort}\"'."
        )
        return 1
    if not actual or not level:
        print("Main unverified. Check the current model and effort in /model.")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
