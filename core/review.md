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

Before a production transition, such as a cutover or live migration, get an
independent review of the whole procedure. Start only when all of this holds:

- Each step that changes or restores state is a command, or assigned to a
  named operator, with an expected result.
- Each state shows a different result, so no check passes in the wrong one.
- Each point of failure has a rehearsed check and rollback, even before the
  first checkpoint.
- The old recovery path stays open until a check proves the new system has
  taken over. A completion marker is not proof.
- Forward steps share an enforced cutoff that protects recovery time. Rehearse
  a step that ends at the cutoff and one that overruns it.
- Each owner handoff names the reviewed version and the result to accept. If a
  later review invalidates it, mark it superseded and review the replacement
  before sending it.

After all phases run global checks and request a fresh review of the entire
change from the original base, including new files. Inspect final status.
Only on success mark `- [x] Integration` under Final verification (add the
section to older plans). Record the evidence.
