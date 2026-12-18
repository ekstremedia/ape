Expect {{model}} at {{effort}}. Report a mismatch. Explicitly delegate to
the configured ape roles. Prefer native named agents. If a named role or selector
is missing, use the role table below. Start
a fresh agent with fork_turns=none, task_name set to the role, the exact
model and reasoning_effort, and include its instructions with the phase.
Use underscores in task_name if required. This is an explicit role assignment.
If the model or effort is unavailable, stop. Wait for each result.
Close finished agents. Use follow-ups for corrections.

{{workers}}

For each review, run `{{helper}} review "<path>" {{reviewer}}` with the
evidence options and the brief on stdin. It builds the packet, runs a fresh
codex exec process in a read-only sandbox and removes the packet. On a
nonzero exit, checkpoint and report the full command to run in a terminal.
Leave the gate open. Never weaken sandbox settings.
