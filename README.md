# <img src="docs/ape.svg" alt="" width="40" align="absmiddle"> Agent Plan and Execute

Write a plan in Claude Code, Codex or Google Antigravity. Run it in a fresh
session with smaller workers and independent review. The Markdown file keeps
your place between sessions.

[Quick start](https://ekstremedia.github.io/ape/) · [Guide](https://ekstremedia.github.io/ape/guide.html) · [Model defaults](core/roles.toml)

**Preview.** Review the plan before running it. Agents work in your checkout
with your client's permissions. Keep a backup of uncommitted work.

## Install once

Use macOS or Linux, Git, Python 3.11+ and a signed-in coding client.

```sh
git clone https://github.com/ekstremedia/ape.git ~/.ape/src
~/.ape/src/ape install
```

Restart your client. This installs skills for all three clients.
For one Git project, run the install command with `--local` in that repository.
For one client, add `--agent claude`, `--agent codex` or `--agent agy`.

## Use your usual chat

In Claude Code, start with Fable and plan mode off.

```text
/make-plan Login reject expired sessions
```

Read `plans/Login.md`, then run these commands one at a time.

```text
/clear
/model sonnet
/effort medium
/execute-plan plans/Login.md
```

Run the execution command again to resume. For foreground delegation,
start Claude with `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1 claude`.

| Client | Plan | Execute or resume | Handoff |
| --- | --- | --- | --- |
| Claude Code | `/make-plan` | `/execute-plan` | `/run-plan` |
| Codex | `$make-plan` | `$execute-plan` | `$run-plan` |
| Antigravity | `/make-plan` | `/execute-plan` | `/run-plan` |

Claude can run a fork from the planning session. Codex and Antigravity show
the fresh-session command. If a name is taken, use the [namespaced commands](https://ekstremedia.github.io/ape/guide.html#help).

## Optional terminal launcher

Native commands work without `ape` on PATH. To have the launcher select the
model and effort, add the checkout to PATH and choose a client.

```sh
export PATH="$HOME/.ape/src:$PATH"
ape
ape execute plans/Login.md --agent codex
```

## Development

`./ape test` runs offline checks. `./ape build` renders the default installations
under `dist/`. See [the founding plan](plans/InitialPlanForApe.md) for release criteria.

Derived from [claude-code-plan-and-execution](https://github.com/ekstremedia/claude-code-plan-and-execution/tree/v0.7.0). [MIT](LICENSE).
