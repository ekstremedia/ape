## Checks and waits

Plan one required full-suite run at final integration after all phases, even
for ten phases. Honour earlier project or plan gates and opt-in restrictions.
Account for per-commit checks before agreeing commit timing.

Share a check log through the plan. For each invocation record command, scope,
reason, cases, exit/result and relevant inputs. Record revision, dependencies,
settings and device as applicable. For staged, unstaged and untracked inputs
use the helper with `inputs <file> ...` on relevant safe source, test and
config files. Record paths and digest. Check for new inputs too. Exclude
unrelated edits, locks, logs and secrets. Reuse verified passes across phases,
workers, reviews and resumes only when the relevant inputs still match.
A handoff alone never warrants a rerun. Recheck uncertain or changed inputs
and satisfy explicit repeat requirements. Keep skips, missing devices and
incomplete reviews visible. Leave `- [ ] Integration` unchecked until both
required verification and independent final review pass.

During repairs start with the smallest failing case or file. Expand for
shared changes, batch related fixes before a broader check and defer shared
checks that can wait. If integration fails, verify repairs narrowly then
rerun the required suite on the corrected tree before closing integration.

Checkpoint the pending command and scope before a long check.
Prefer completion notifications for checks, agents and scheduled gates.
Otherwise use the longest supported interruptible wait. Keep one process
and its handle. On a status question report the checkpoint and continue
waiting on that handle. Never poll unchanged logs or restart for status.
Bound output to a short tail and relevant failure details. Capture the real
exit once. On interruption confirm process state, checkpoint and release
the claim on a clean stop. Reconcile any surviving process before retrying.
