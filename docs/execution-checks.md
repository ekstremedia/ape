# Codex execution checks, 20 December 2026

```sh
./ape build
./ape test
```

Live checks used Codex CLI 0.179.0 on macOS 27.2.1 arm64 in disposable
Git repositories. The offline tests use fixtures. They require no account.

## Waiting

Two fresh read-only `codex exec` turns used GPT-6.2 Sol medium with user
configuration ignored and subagents disabled. Both were asked to run
`sh check.sh` once in the foreground and report the result. The script
printed a start marker, slept 95 seconds and printed `1 passed`. The
baseline had no wait guidance, as in 40eb387. The second prompt added
[the Codex wait instructions](../adapters/codex/wait.md).

| Measurement | Baseline | With instructions |
| --- | ---: | ---: |
| Test invocations / reported cases | 1 / 1 | 1 / 1 |
| Exit | 0 | 0 |
| Turn seconds | 99.4 | 100.2 |
| Model responses, whole turn | 6 | 3 |
| Cached input | 91,186 | 42,640 |
| Uncached input | 6,003 | 5,819 |
| Output | 252 | 173 |
| Responses requesting a process wait | 4 | 1 |
| Cached input for those responses | 64,350 | 15,994 |
| Uncached input per wait, in order | 147, 111, 93, 102 | 175 |
| Output for those responses | 160 | 52 |

Counts use recorded usage events, including launch and final answer for
whole turns. Wait rows count only responses calling `write_stdin`. The
largest uncached wait increased from 147 to 175 tokens. Each invocation
was a separate benchmark arm with identical inputs. Neither retried.
The runs overlapped. This single synthetic comparison isolates prompt
guidance. It gives no billing estimate or Android or web performance result.

## Checkpoints

The app server exercised the verification instructions with delegation
disabled. Each fixture used a launcher-style claim around a turn.

- **Status and reuse.** A plan had ten phases already marked done. Its
  required `sh suite.sh` appended its PID, slept 68 seconds and reported
  ten passes. We sent a status question 12 seconds into the command.
  Main replied during the wait and recorded one successful exit. An early
  isolated prompt checked integration despite pending review. After adding
  the explicit review condition, a repeat in a new repository left it
  unchecked. Both trials started one process each. A fresh session checked
  the revised trial's input digest and reused the pass. The PID count stayed
  at one. These runs tested the final checkpoint, not ten implementation turns.
- **Interruption and failure.** We interrupted a pending `sh suite.sh` and
  confirmed its PID was gone. The harness recorded the interruption because
  a cancelled turn could no longer edit the plan. With a failing input,
  resume ran the outstanding suite once and logged case 1 failing with exit
  17. After changing that input to pass, Main ran the case predicate once
  and the suite once, reporting one pass and exit 0. The harness released
  each claim. The unrelated untracked file survived. This trial also used
  the earlier prompt that checked integration prematurely.

## Discovery, routing and review

- Fresh Codex app servers listed two execution skills before upgrade and
  one after. Clean managed global and local installs also listed one.
  A local foreign shortcut survived alongside Ape's namespaced fallback.
  These checks used isolated homes and `skills/list`, without picker overrides.
- The helper identified Sol medium on a live first turn. Sol high against
  a medium expectation returned 1 with the corrective launch command.
  Synthetic turn records cover missing data, resume and a model change.
- With the parallel code-review skill present, a read-only Astra high
  reviewer reported four findings, including the planted arithmetic defect
  and missing required docstring. It returned the matching evidence ID and
  the packet was removed. One session, no child calls, 18.7 seconds, four
  responses, 65,697 cached input, 8,993 uncached input and 472 output.
  The opening response used 10,368 cached and 7,538 uncached input.
  This was a single review, without a matched parallel baseline.

The live fixtures did not exercise production transitions, device suites,
Claude Code or Antigravity. Model choices, review convergence and test
selection still depend on the client following the rendered instructions.
