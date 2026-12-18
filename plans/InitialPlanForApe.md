# ape — Agent Plan and Execute

A lightweight, model-agnostic workflow for Claude Code and Codex. Google Antigravity is in preview (phase 11).

## Plan metadata

- **Base commit:** Empty repository. Reuse selected components from [v0.7.0](https://github.com/ekstremedia/claude-code-plan-and-execution/tree/v0.7.0), revision `bf4438b`.
- **Branch:** main
- **Planning date:** 2026-12-18
- **Goal:** Plan with a strong model, delegate execution to smaller models and resume across clients.
- **User-visible success criteria:** Complete multi-phase work in a fresh interactive session with visible progress. Interrupt it and safely continue in another supported client.
- **Non-goals:** Changing the predecessor, automatic provider switching, a database, a hosted service or a background daemon.
- **Constraints:** MIT, clean history, standard library Python, minimal shell. Keep native permissions and user customizations. Never silently change model.
- **Global verification:** Run the offline test suite, build twice and compare outputs, check the website and complete the real-client scenarios in phase 10.

This records the founding decisions. Keep subsequent evidence and deviations in the execution record.

## Phase 1 — Project identity

- [x] Status: done
- **Risk:** low
- **Suggested worker:** implementer

Create a clean public repository at `ekstremedia/ape` with CLI name `ape`, GitHub Pages at
`https://ekstremedia.github.io/ape/`, original attribution and MIT license. Keep the previous project available independently.
Record writing and development conventions in AGENTS.md. Verify a clean, portable checkout without personal data.

## Phase 2 — Shared workflow

- [x] Status: done
- **Risk:** medium
- **Suggested worker:** implementer

Keep planning, execution, review, recovery and the Markdown template in core. Compose self-contained skills deterministically with native adapters. Verify generated output in CI.

Planning delegates independent research, verifies decisive evidence, records behavioural acceptance criteria and risks and writes only the plan. Specify logical workers instead of models. Finish with exact execution commands.

Execution protects existing edits and checks drift. Give each worker one phase with constraints and dependencies. Wait, inspect actual changes including staged and untracked files, send fixes back and record results. Require fresh independent review after risky phases and at integration. Track accepted and declined findings. Run global checks before completion. Commit and push only as requested.

Autonomous by default. Resolve technical choices via an advisor, record decisions and continue. Interactive mode asks about significant design decisions. Both stop on scope changes, missing authorization and unsafe ambiguity. Escalate difficult work during planning or execution, including on worker request. Return routine work to a normal worker after advice.

## Phase 3 — Configuration and model routing

- [x] Status: done
- **Risk:** medium
- **Suggested worker:** implementer

Resolve explicit options over project `.ape/config.toml`, then user `~/.ape/config.toml`, then defaults. Generate native definitions, detect stale settings and support refresh. Validate the actual identifiers and effort supported by each client.

| Role | Claude | Codex | Effort |
|---|---|---|---|
| Planner | Fable | GPT-6.3 Astra | high |
| Researcher | Haiku | GPT-6 Luna | medium |
| Orchestrator | Sonnet | GPT-6.2 Sol | medium |
| Implementer | Sonnet | GPT-6.2 Sol | high |
| Quick implementer | Haiku | GPT-6 Luna | medium |
| Senior implementer | Opus | GPT-6.3 Astra | high |
| Reviewer | Opus | GPT-6.3 Astra | high |
| Decision advisor | Opus | GPT-6.3 Astra | high |

## Phase 4 — Claude Code

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer

Preserve foreground execution, review gates, run logging, model diagnostics and relevant tests from the original workflow. Validate this primary path in a disposable project.

```text
/ape:plan RefreshTokens fix session expiration
/clear
/model sonnet
/ape:execute plans/RefreshTokens.md
```

## Phase 5 — Codex

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer

Use native skills and custom agents. Plan with `$ape-plan RefreshTokens fix session expiration`.
Start a fresh lower-model session and run `$ape-execute plans/RefreshTokens.md`.
Verify routing and review isolation. Use a separate read-only process for review where inherited permissions preclude isolation.

## Phase 6 — Installation and CLI

- [x] Status: done
- **Risk:** medium
- **Suggested worker:** implementer

Support global installation by default and optional local installation. Allow either client or both. Preserve unrelated files, customized workers, user configuration and plans during updates and removal. Detect CLI conflicts. Support plugin distribution where practical. Doctor verifies wiring and reports platform limitations.

```sh
ape install
ape install --agent claude
ape install --agent codex
ape install --local
ape doctor
ape update
ape uninstall
ape plan RefreshTokens "Fix session expiration"
ape execute plans/RefreshTokens.md
ape execute plans/RefreshTokens.md --agent codex
ape execute plans/RefreshTokens.md --interactive
ape resume plans/RefreshTokens.md
```

## Phase 7 — Recovery and portable execution

- [x] Status: done
- **Risk:** high
- **Suggested worker:** senior-implementer

Keep Markdown authoritative. Preserve old checkboxes. Record executor, changes, verification, review, decisions, commits and outstanding work. Mark unfinished phases in progress or blocked. Checkpoint before stopping, reread after compaction, reconcile partial changes and repeat uncertain checks. Prevent simultaneous execution of the same plan. Test both directions of cross-client recovery, including uncommitted work.

## Phase 8 — Launcher and handoff

- [ ] Status: in progress
- **Risk:** high
- **Suggested worker:** senior-implementer

Start a fresh interactive terminal with the chosen model and effort. Keep progress, steering and permission prompts visible. Show observed worker activity, checks, reviews and timing. Distinguish configured from observed routing. Use native progress, Claude run logs and Codex events where available. Bound recovery attempts and detect stalls.

Offer `/ape:run` and `$ape-run` when isolated delegation can preserve routing. Otherwise explain the limitation and provide the fresh-session command.

## Phase 9 — Documentation and website

- [x] Status: done
- **Risk:** low
- **Suggested worker:** implementer

Publish a responsive Catppuccin Mocha site with an original pixel-art ape, workflow diagram, client tabs, one copyable example and links to concise reference material. Test mobile, keyboard access, contrast and links.

Keep the README below 500 words. Aim for a two-minute quick start. Show commands first. Explain each concept once, keep prompts concise and avoid filler throughout.

## Phase 10 — Validation and release

- [ ] Status: in progress
- **Risk:** high
- **Suggested worker:** senior-implementer

CI uses fixtures and simulated CLI processes. Cover plan compatibility, routing, generation, lifecycle, collisions, subprocess failures, review, escalation, recovery, dirty worktrees and website links.

Before stable release, verify both clients on real multi-phase work. Observe model selection, sustained foreground progress, escalation, independent review, interruption, compaction, both cross-client handoffs, coexistence with the original project and a clean installation from the published instructions. Record versions and limitations.

| Milestone | Target |
|---|---|
| 0.1.0 | Shared workflow and Claude Code |
| 0.2.0 | Codex |
| 0.3.0 | Installation, CLI and configuration |
| 0.4.0 | Recovery and portable execution |
| 1.0.0 | Validated dual-platform release with website |

## Phase 11 — Google Antigravity and agy

- [ ] Status: in progress
- **Risk:** high
- **Suggested worker:** senior-implementer

Add a Google Antigravity adapter for the app and its `agy` CLI. Prioritize a
fresh interactive terminal session. Keep the shared plan format unchanged.

### Proposed CLI

```sh
ape install --agent agy
ape doctor --agent agy
ape plan Login "Reject expired sessions" --agent agy
ape execute plans/Login.md --agent agy
ape resume plans/Login.md --agent agy
```

- Verify app and CLI skill discovery separately. Give Antigravity skills distinct
  names so they can coexist with Codex in [the shared workspace skills directory](https://antigravity.google/docs/cli/gcli-migration/).
  Test global and local install, refresh, update and uninstall. Preserve the existing
  meaning of `--agent both` for Claude and Codex. Add `--agent all` for all three.
- Resolve Gemini roles from `[agy]` using the existing configuration precedence.
  Check available models and effort levels before selecting defaults. Validate
  delegation, senior escalation and read-only review independently. Leave the
  gate open if isolation cannot be enforced.
- Launch a fresh session with `agy --prompt-interactive`, `--model` and `--effort`.
  Resume from Markdown rather than the most recent conversation. Keep permission
  prompts and progress visible. Provide the terminal handoff in the app when
  native routing cannot be verified.

### Acceptance checks

Use fake clients in CI. In a disposable repository, plan in the app, execute
with agy, interrupt mid-phase and resume with Claude Code or Codex. Test the
reverse handoffs with uncommitted changes. Confirm no repeated work, correct
model selection and independent review. Verify that removing agy leaves both
other clients intact. Publish tested versions, limitations and a quick start
on the website and in the README.

### Phase 11 checks

- Implemented the agy launcher, native roles and skills, lifecycle commands and model preflight.
- Verified model discovery, local installation alongside Claude and Codex, and the
  three slash commands on agy 1.5.32. The interactive launcher showed Carbon
  at medium effort. Print mode requested approval for the
  reviewer and returned no findings payload. Treat that as an incomplete review.
- On agy 1.6.0, a print-mode research request was denied despite a successful
  process exit. The planner must be able to locate files itself.
- Pending live checks include app discovery, worker escalation, read-only enforcement
  and resuming real partial changes in both directions.

## Execution record

The preview includes the core, adapters, CLI, site and offline tests.
The stable release remains open. Recheck these results when updating either client.

- Claude Code 2.1.352 wrote a two-phase arithmetic plan with Fable.
- Codex CLI 0.179.0 ran phase one on Sol with a Luna worker. It added four tests,
  verified three expected failures, checkpointed and released the claim.
- Claude resumed the uncommitted tree. Sonnet delegated the fix to Haiku.
  All four tests passed and Opus reviewed the full change. No commit was requested.
- A Codex read-only shell denied a test write. A separate Astra review found no issues.
- These were short, noninteractive runs. The offline suite covers lock contention,
  stale files, overrides, recovery boundaries, generation and installation.
- A clean clone installed and removed both clients in a temporary home.
  All 31 tests passed locally and on GitHub Actions across macOS and Ubuntu
  with Python 3.11 and 3.14. Two independent renders matched.
- The published site matched the source. The client switch updated the examples
  at viewport widths from 320 to 1050 pixels.
- Still to verify before stable release: sustained interactive use, real compaction,
  escalation, restart after client failure and automatic hook loading in a trusted project.
- Claude Code 2.1.352 ran a read-only fork with a quoted plan path. The plugin
  logged the full title alongside the predecessor plugin. A local install logged
  only with explicit hook loading in the untrusted print-mode checkout.

### Native commands

Install all three adapters by default. Keep the launcher optional after installation.
Use the original short command names where available and keep namespaced fallbacks.

- With no `ape` on PATH, Claude Code 2.1.352 ran `/make-plan` and `/execute-plan`
  in separate sessions. The fix passed four tests, completed review and released the lock.
- In the same local install, Codex CLI 0.179.0 resolved `$execute-plan` to the
  Codex helper and roles. agy 1.6.0 returned the handoff for `/run-plan`.
  These were discovery checks only.

### Distribution and updates

Build each client’s plugin and manual download with the installer’s renderer.
Preserve the same default roles, review gates, locks and recovery procedure.
Compare the output in CI, allowing plugin paths and namespacing to differ.

- Every passing push to main publishes a numbered preview. For a stable release,
  tag a reviewed commit with `vMAJOR.MINOR.PATCH` and push that tag. The checks
  must pass again before publication. Verify the release assets against
  `SHA256SUMS` and test the three installation methods in a disposable home.
- Use Python 3.11+ for `python3 cli/bundles.py preview-1 dist/packages`.
  Only publish from Actions. Never commit generated downloads.
- Claude Code 2.1.352 validated the marketplace and plugin. Codex CLI 0.179.0
  installed the local marketplace plugin. agy 1.6.0 validated and installed
  three skills and six agents. These checks cover packaging. Full plugin
  execution and review isolation still need live validation.
- Downloaded preview-9 and checked all seven ZIPs against the local build.
  Claude reported a cache miss when registering a loose JSON file. A catalog
  directory and an explicit URL source both loaded the plugin after restart.
  Checked the CLI fast-forward and project auto-update with a mock coding client.

## Deviations and declined findings

- Codex blocked a lock in Git metadata. Claims now live beside the plan.
- Some Codex sessions expose only a generic spawn tool. The skill passes the
  configured model, effort and role instructions explicitly in that case.
- Use project-local installation for project-specific role overrides.
  Plugin builds remain in preview until routing and permissions are verified.

## Final verification

- [ ] Integration
