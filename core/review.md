## Review gates

Request one fresh independent review after each high-risk phase, including
security, auth, migration, public API and shared infrastructure changes even
if mislabeled. One reviewer checks both spec and conventions. Further
delegation requires explicit authorization.

Use the helper with `--base <phase starting revision>` or `--integration`
for the plan base. For older plans use a verified starting revision or ask.
Pass `--protected "<path>"` for unrelated user edits. Include an approved
`--criteria "<excerpt>"` covering the gate. Before launch check the reviewer
can inspect the criteria and required files without violating exclusions.
List permitted paths, earlier work, external actions and check log in the
brief. Resolve conflicts locally. Never send the cleanup key to a reviewer.

Freeze changes during review. For manual packets the evidence command prints
path then cleanup key. On failure finish with an empty reported ID. Require
a findings count or "No findings." and matching ID. Leave failed, empty or
incomplete gates open. Reconcile requested checks against the log.

Track each finding by criterion, blocking reason, disposition and evidence.
Carry verified dispositions forward while inputs match. Delegate accepted
fixes including sibling failure paths. Repeat review after material fixes.
If consecutive rounds reveal related blockers, report elapsed time, rounds
and test breadth. Group them and resolve the underlying design choice once
before more patches. Keep unresolved blockers open.

Before production transitions independently review the integrated procedure.
Require executable or assigned operator steps, distinct observable states
and rehearsed verification and rollback at every failure point, even before
the first checkpoint. Retain old recovery until authority is proven. Enforce
shared forward cutoffs protecting recovery time. Exercise boundary and overrun.
Bind owner handoffs to reviewed versions and acceptance signals. Visibly
supersede invalidated instructions and re-review before replacement.

After all phases run global checks and request a fresh review of the entire
change from the original base, including new files. Inspect final status.
Only on success mark `- [x] Integration` under Final verification (add the
section to older plans). Record the evidence.
