Expect {{model}} at {{effort}}.
Use invoke_subagent with the exact agent name and Workspace="inherit".
Send corrections with send_message to the idle worker's conversationId
when available.
Wait for the final result, including for workers that report asynchronously.
If the client cannot use the required role, checkpoint and stop.

For each gate, run `{{helper}} evidence "<path>"` with the evidence options.
Invoke a fresh ape-agy-reviewer with the printed packet path, test results
and the review criteria. The reviewer has only file reading and messaging.
If it has shell or edit access, or cannot inspect the change, leave the gate
open. Never substitute self-review. Afterwards run
`{{helper}} finish "<packet>" "<cleanup key>" "<reported ID>"`, also after a
failed review. A failed command, permission denial, empty result or missing
report is an incomplete review, even if the client exits successfully.
If review is incomplete, checkpoint and stop.
