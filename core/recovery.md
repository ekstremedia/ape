## Preflight and recovery

On entry and after compaction reread the plan, git status --short, branch,
HEAD and base diff. Accept legacy bare Status checkboxes and missing records.
Protect pre-existing edits, including untracked and staged files. Check base
drift and earlier results against the working tree. Stop on ambiguous ownership
or invalidated requirements. Never reset the tree.

For in-progress or blocked work inspect partial changes and external effects.
Recheck uncertain outcomes before retrying. Never replay a migration or other
side effect blindly. Keep previous rulings. Checkpoint before stopping.
If all phases are checked but integration is outstanding, run integration.

For a direct native invocation, first run `ape claim <path>` once. Stop on
failure. Save the returned token and run `ape release <path> <token>` before
exiting. Never unlock another run. A launcher-claim means the launcher
owns the lock and handles release. Keep the same claim after compaction.
