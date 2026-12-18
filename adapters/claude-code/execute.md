Expect {{model}} at {{effort}}. Report any mismatch. Delegate in the foreground
using Agent. Resume fixes with SendMessage. Use ape-reviewer for review.
If a delegation returns asynchronously, wait for its result and recheck
routing. Stop on a tier change. For foreground delegation launch Claude with
CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1.
The reviewer has only Read, Glob and Grep. Before each review run
`{{helper}} evidence "<path>"` with the evidence options and give the
reviewer the printed packet path. Afterwards run
`{{helper}} finish "<packet>" "<cleanup key>" "<reported ID>"`, also after a
failed review. If either command fails, leave the gate open.
