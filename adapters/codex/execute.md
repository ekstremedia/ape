Expect {{model}} at {{effort}}. Report a mismatch. Explicitly delegate to
the configured ape roles. Prefer native named agents. If the spawn tool only
has task_name, model and reasoning_effort, use the role table below. Start
a fresh agent with fork_turns=none, task_name set to the role, the exact
model and reasoning_effort, and include its instructions with the phase.
Use underscores in task_name if required. This is an explicit role assignment.
If the model or effort is unavailable, stop. Wait for each result.
Close finished agents. Use follow-ups for corrections.

{{workers}}

For each review run ape review <plan-path> with the review brief on stdin.
If a sandbox or login prevents this, checkpoint and ask the user to run
that command from a terminal. Never weaken sandbox settings to get a review.
