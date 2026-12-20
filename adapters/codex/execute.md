Execute or resume here, including on the first turn. Never redirect a launcher
claim to a fresh session. Before delegation on entry, resume, each new turn
and after interruptions run `{{preflight}} {{model}} {{effort}}` and show
the Main result. Compare any live client selection too. If unavailable say
unverified. Requested flags and worker settings prove nothing about Main.
On mismatch warn before spawning, show `codex --model {{model}} -c 'model_reasoning_effort="{{effort}}"'`
and wait for correction or explicit override. Record any known change source.

Explicitly delegate to named ape roles. Use fork_turns=none for independent
briefs where supported. If a selector is missing, start a fresh agent with
fork_turns=none, task_name set to the role (underscores if required), exact
model and reasoning_effort and the instructions below. Stop if unavailable.
Use follow-ups for corrections. Close finished agents. Record opening input
and cache by role where available, including any authorized child sessions.

{{wait}}

{{workers}}

For each review, run `{{helper}} review "<path>" {{reviewer}}` with the
evidence options and the brief on stdin. It builds the packet, runs a fresh
codex exec process in a read-only sandbox and removes the packet. On a
nonzero exit, checkpoint and report the full command to run in a terminal.
Leave the gate open. Never weaken sandbox settings.
