Expect {{model}} at {{effort}}. Report any mismatch. Delegate in the foreground
using Agent. Resume fixes with SendMessage. Use ape-reviewer for review.
If a delegation returns asynchronously, wait for its result and recheck
routing. Stop on a tier change. For foreground delegation launch Claude with
CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1.
The reviewer has only Read, Glob and Grep. Supply the actual phase diff,
including staged changes, and the paths of new files for direct inspection.
For integration include the full change since the plan base.
