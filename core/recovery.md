## Preflight and recovery

On entry and after compaction reread the plan, git status --short, branch,
HEAD and base diff. Accept legacy bare Status checkboxes and missing records.
Protect pre-existing edits, including untracked and staged files. Check base
drift and earlier results against the working tree. Stop on ambiguous ownership
or invalidated requirements. Never reset the tree.

For in-progress or blocked work inspect partial changes and external effects.
Recheck uncertain outcomes before retrying. Never replay a migration or other
side effect blindly. Keep previous rulings. Checkpoint before stopping.
If all phases are checked but integration is outstanding, resume the remaining integration gates.

The installed helper is `{{helper}}`. Use the repository root as the working
directory. A launcher-claim means the launcher owns the lock and releases it.
Otherwise, before editing, run the helper with `claim "<path>"` once. Stop on
failure. Save the token. Keep the same claim after compaction. Run the helper
with `release "<path>" <token>` on completion or a clean stop. Never unlock
another session. Note the path and cleanup key of each evidence packet you create until
`finish` removes it. After compaction finish only packets you noted. Leave
other packets alone.
