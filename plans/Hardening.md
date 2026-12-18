# Hardening Ape

## Plan metadata

- **Base commit:** de4f74bb2e61fa1ec743a6de7cb61449fc55cfec
- **Branch:** main
- **Planning date:** 2026-12-18
- **Goal:** Give reviewers complete evidence, restore Claude's run log and keep each client on its own workflow.
- **Success criteria:** The installer, manual downloads and plugins use the same procedures. A missing review blocks completion. Short commands work alongside other installations.
- **Non-goals:** Model changes, extra launcher features, automatic trust changes, lock relocation or a stable release. Keep the live release gates in [Phases 8, 10 and 11](InitialPlanForApe.md#phase-8--launcher-and-handoff).
- **Constraints:** Follow AGENTS.md. Protect existing edits and installed files. Never change Git ignore settings. Use only disposable repositories for client checks. Keep execution records short and public. Exclude machine paths, transcripts and credentials.
- **Global verification:** Run `./ape test`, compare two clean builds and inspect the release ZIPs. Record live observations separately from offline assertions.

## Phase 1 — Complete review evidence

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer
- **Objective:** Review the actual changes, including work that predates a commit or crosses a session boundary.
- **Evidence:** At the base, cli/native.py:50-69 returns the review process exit code alone. adapters/claude-code/execute.md:6-8 relies on the parent to reproduce the diff. core/reviewer.md:58 asks reviewers to rerun checks they may lack permission to run.
- **Scope:** Native helper, review and recovery instructions, adapter prompts and tests.
- **Behaviour:** Generate a private, per-review file under the workspace's `.ape/`. Include the reviewed revision, committed changes from the specified base, staged and unstaged diffs and an inventory of untracked paths. Review new files directly. Keep pre-existing edits distinguishable using the starting record. Use a phase baseline for phase reviews and the original plan base for integration. Refuse invalid revisions, unsafe destinations and incomplete evidence. Avoid reading untracked secrets automatically. Exclude the packet and lock from review evidence. Clean up only this review's files, including on failure. Keep locks beside plans.
- **Gate:** Supply evidence to read-only reviewers without expanding permissions. Request additional checks from the executor. Fail on empty output or a failed Codex review. Preserve the existing review command for older plans.
- **Checks:** Exercise real Git fixtures with pre-existing edits, multiple commits, staging, unstaged changes, new files, spaces, invalid bases, symlinks and cleanup. Simulate empty, failed and successful reviewers.
- **Done when:** No missing or unreadable evidence can silently produce a passing review. Tests show the index and user files are unchanged.
- **Dependencies:** None.

### Execution record

- Sonnet delegated the first implementation to Opus in a disposable checkout.
  Opus and Astra reviewed it. Codex applied the fixes in the working checkout.
- Git fixtures covered drift, rename, binary and secret handling, cleanup and
  unchanged index bytes. Missing verdicts and mismatched evidence IDs failed.

## Phase 2 — Claude run log

- [x] Status: done
- **Risk:** high
- **Suggested worker:** implementer
- **Objective:** Show the correct plan, worker and review activity during a fork.
- **Evidence:** cli/bundles.py:60-64 omits hooks. cli/render.py:149 and adapters/claude-code/hooks/register.ts:583 disagree on the plan label. Lines 46-48 of the hook expect bare agent names.
- **Scope:** Claude hooks, renderer, bundles and tests.
- **Behaviour:** Package the same hook module in the plugin. Recognize bare and Ape-qualified roles. Align the run marker and plan argument, including quoted paths with spaces. Preserve the foreground path and existing permissions.
- **Checks:** Inspect both builds and the plugin ZIP. Exercise plan parsing, matching roles and reviewer output with fixture events. Validate the plugin and attempt a trusted interactive fork in a disposable checkout without changing the user's trust settings.
- **Done when:** Artifacts and event handling agree. Record any client-only gaps under the existing Phase 8 gate.
- **Dependencies:** Keep Phase 1's helper references valid.

### Execution record

- Codex packaged the Claude module, isolated the marker from the predecessor
  and added event tests for bare and qualified roles, quoted paths and failures.
- Claude Code 2.1.352 logged a plugin fork. Direct loading required an explicit
  plugin directory in the untrusted fixture. See Phase 8 for the remaining check.

## Phase 3 — Client isolation and delegation

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer
- **Objective:** Prevent unintended activation and cross-client execution.
- **Evidence:** cli/render.py:120-183 and 209-211 generate global Codex skills that Antigravity can discover. cli/install.py:41-78 handles collisions only for SKILL.md. cli/agy_client.py:12-14 rejects flash_lite and the custom researcher can read only supplied paths.
- **Scope:** Renderer, adapters, installer, release packaging and tests.
- **Behaviour:** Require explicit invocation with each client's supported policy. Include Codex's `agents/openai.yaml` in ownership and packaging. Never attach policy to someone else's shortcut. Guard shared paths and single-client installs. Keep namespaced fallbacks usable. Use read-only Antigravity research for discovery when verified, otherwise have the planner locate paths for the restricted researcher. Inherit the workspace, send fixes to the same available worker and allow flash_lite as an override. Keep current defaults and reviewer restrictions.
- **Checks:** Test both scopes, one and all clients, shortcut collisions, both uninstall orders, missing adapters, direct and plugin policies, and rendered delegation instructions.
- **Done when:** No Codex procedure is selected for Antigravity. Explicit commands remain usable with the appropriate worker and review restrictions.
- **Dependencies:** Preserve the earlier review and hook changes.

### Execution record

- Codex updated the renderer, installer and Antigravity adapter. Tests covered
  shared policies, guarded dispatch and preservation of user-owned commands.
- agy 1.6.0 denied print-mode research. Keep the restricted researcher and
  have the planner supply paths when read-only discovery is unavailable.
- A live Codex CLI 0.179.0 handoff first resolved a sibling path from the
  wrong directory. With the project path specified, Luna found the adapter
  and returned the expected Sol command.

## Phase 4 — Consistent command names

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer
- **Objective:** Use the same action words across install methods.
- **Evidence:** cli/render.py:16-19 and cli/session.py:73-95 use abbreviated actions. cli/bundles.py:68-81 uses long plugin names.
- **Scope:** Skill generation, installer and launcher routing, diagnostics, tests, README and guide.
- **Behaviour:** Keep make-plan, execute-plan and run-plan. Use the same suffixes after `/ape:`, `$ape-` and `/ape-agy-` for direct installs. Retain old names as migration aliases. Respect existing commands, helpers and edits. Update handoffs, fallback suggestions, tests and docs. Preserve the shared plan format and launcher syntax.
- **Checks:** Upgrade a prior install, verify old and new commands, collisions, refresh and removal. Check manual and plugin parity, including helper locations. Keep the README below 500 words.
- **Done when:** New examples and generated handoffs agree. Previously installed commands still work and unrelated skills survive removal.
- **Dependencies:** Phases 1–3.

### Execution record

- Codex aligned the launcher, generated commands, diagnostics and guide.
  Upgraded preview-12 in disposable global and project installs. Tested a
  one-client upgrade followed by removal before updating the other client.
- Fresh installs omit abbreviated names. Managed upgrades keep existing
  aliases and helper paths for customized commands.

## Deviations and declined findings

- All phases started at the recorded base with no unrelated edits. After the
  first Claude review, Codex consolidated the work and used fresh read-only
  Astra reviews across phases. The original Claude run was stopped.
- One ID verifies the packet returned by a reviewer. It cannot prove that
  the reviewer understood every hunk. Per-section IDs would have the same limit.
- Kept the requested design credit. The maintainer supplied the three reviews
  and confirmed their agreement on the direction. Individual recommendations differed.

## Final verification

- [x] Integration
- The final Astra recheck found no blockers. Fixed both minor findings and
  verified final review counts and manual fallback commands in the fixtures.
- All 82 offline tests passed. Two fresh builds matched. All seven ZIPs and
  the marketplace catalog passed checksum verification. Claude and agy
  validated the plugins. Codex CLI 0.179.0 installed the marketplace plugin
  with all three invocation policies in a temporary home.
- Checked the site at four widths from 320 to 1050 pixels. Interactive
  release checks remain in the founding plan.
