Use a normal writable session. Expect {{model}} at {{effort}}. Report a mismatch.
Spawn ape-researcher with a fresh context. If custom roles are unavailable,
stop and report the missing role. Handoff: start a fresh {{executor}} session and use
$execute-plan <path>. Offer $run-plan for handoff instructions.

If the spawn tool has no named agent selector, use fork_turns=none with
task_name ape_researcher, the exact model and reasoning effort below and
the following instructions. Stop if the model or effort is unavailable.

{{workers}}
