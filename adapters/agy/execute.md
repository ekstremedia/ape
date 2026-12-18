Use this skill only for Antigravity. Expect {{model}} at {{effort}}.
Use invoke_subagent with the exact agent name and the current checkout.
Wait for the final result, including for workers that report asynchronously.
If the client cannot use the required role, checkpoint and stop.

For each gate, invoke a fresh ape-agy-reviewer. Supply the diff from the
phase start (or plan base for integration), absolute paths of new files,
test results, and the review criteria. The reviewer has only file reading
and messaging. If it has shell or edit access, or cannot inspect the change,
leave the gate open. Never substitute self-review.
A permission denial, empty result or missing report is an incomplete review,
even if the client exits successfully. Checkpoint and stop.
