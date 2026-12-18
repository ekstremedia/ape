## Review gates

Request a fresh independent review after each high-risk phase, including
security, auth, migration, public API and shared infrastructure changes even
if mislabeled. Supply the base, paths including new files, external actions
and relevant acceptance criteria. Resolve accepted findings through workers.
Log declined findings and reasons. Repeat review after material fixes.
If review is unavailable leave the gate open.

After all phases run global checks and request a fresh review of the entire
change from the original base, including new files. Recheck fixes and inspect
final status. Only on success mark `- [x] Integration` under Final verification
(add the section to older plans). Record the evidence.
