## Review gates

Request a fresh independent review after each high-risk phase, including
security, auth, migration, public API and shared infrastructure changes even
if mislabeled. Give the reviewer an evidence packet from the helper: pass
`--base <phase starting revision>` for a phase, or `--integration` for the
plan base. Pass `--protected "<path>"` for unrelated user edits. List earlier
uncommitted work separately in the brief so the reviewer can inspect it.
Supply external actions and acceptance criteria. The evidence command
prints the path, then the cleanup key. Give only the path to the reviewer.
Do not change files until the review finishes. On failure or an incomplete
report, finish with an empty reported ID. Require a findings count
or "No findings." and the matching ID for a complete report.
Run requested checks. Delegate accepted fixes. Log declined findings and reasons. Repeat
review after material fixes. If the review or its evidence fails, or the report
is empty, leave the gate open. For older plans without a recorded revision,
use `--base` with a verified starting revision. If unknown, stop and ask.

After all phases run global checks and request a fresh review of the entire
change from the original base, including new files. Recheck fixes and inspect
final status. Only on success mark `- [x] Integration` under Final verification
(add the section to older plans). Record the evidence.
