# <img src="docs/ape.svg" alt="" width="40" align="absmiddle"> Agent Plan and Execute

Write a plan in Claude Code, Codex or Google Antigravity. Run it in a fresh
session with smaller workers and independent review. The Markdown file keeps
your place between sessions.

[Quick start](https://ekstremedia.github.io/ape/) · [Guide](https://ekstremedia.github.io/ape/guide.html) · [Model defaults](core/roles.toml)

**v0.1.5** · Antigravity and plugins are in preview. Review the plan before
running it. Agents work in your checkout with your client's permissions.
Keep a backup of uncommitted work.

## Install once

Use macOS or Linux, Git, Python 3.11+ and a signed-in coding client. Pick one method.

- **Manual** · Download [ape-all.zip or a single client](https://github.com/ekstremedia/ape/releases/latest). Copy the contents of `global/` to your home folder or `local/` to your project, including hidden directories. Skip existing skill folders and files.
- **Plugin** · Follow the [client instructions](https://ekstremedia.github.io/ape/guide.html#plugins). Claude plugin commands start with `/ape:`.
- **CLI** · Install v0.1.5 and manage updates from the terminal.

```sh
git clone --branch v0.1.5 https://github.com/ekstremedia/ape.git ~/.ape/src
~/.ape/src/ape install
```

Restart your client. The CLI installs skills for all three clients.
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

From the planning session, Claude can run a fork. Codex and Antigravity show
the fresh-session command. In a fresh Codex session, `$run-plan` executes or
resumes the plan directly. If a name is taken, use the [namespaced commands](https://ekstremedia.github.io/ape/guide.html#help).

## Optional terminal launcher

Native commands work without `ape` on PATH. To have the launcher select the
model and effort, add the checkout to PATH and choose a client.

```sh
export PATH="$HOME/.ape/src:$PATH"
ape
ape execute plans/Login.md --agent codex
```

## Updates

Finish active sessions first. For managed installs, use `ape update` for
releases or `ape update --preview` for tested main builds. Add `--local` for a
project install. See [updates](https://ekstremedia.github.io/ape/guide.html#updates)
for manual downloads, plugins and opt-in automatic updates.

## Development

`./ape test` runs offline checks. `./ape build` renders the default installations
under `dist/`. See the [release criteria](plans/InitialPlanForApe.md) and [hardening plan](plans/Hardening.md).

Derived from [claude-code-plan-and-execution](https://github.com/ekstremedia/claude-code-plan-and-execution/tree/v0.7.0). [MIT](LICENSE).
