# <img src="docs/ape.svg" alt="" width="40" align="absmiddle"> Agent Plan and Execute

Write a plan in Claude Code, Codex or Google Antigravity. Start a fresh session on a smaller model
to delegate each phase, run tests and request independent review.
The plan stays in your repository, so you can switch clients between phases.

[Quick start](https://ekstremedia.github.io/ape/) · [Guide](https://ekstremedia.github.io/ape/guide.html) · [Model defaults](core/roles.toml)

**Preview.** Review the plan before running it. The agents work in your
checkout with your client's permissions. Keep a backup of uncommitted work.

## Install

Use macOS or Linux, Git, Python 3.11+ and a signed-in coding CLI.
Check `command -v ape` first. If another tool owns that name, use a dedicated
shell for this workflow.

```sh
git clone https://github.com/ekstremedia/ape.git ~/.ape/src
export PATH="$HOME/.ape/src:$PATH"
ape install
ape doctor
```

Add the export to your shell profile. `ape install` adds support for all three
clients. It doesn’t install the CLIs themselves.

- For one Git project, run `ape install --local` in the repository.
- For one client, use `ape install --agent codex` (or `claude` or `agy`).
- Combine the flags to limit both scope and client.

## Try it

Run `ape` for a quick start and client status. Use `ape --help` for all commands.

From a project you trust, run the commands one at a time.

```sh
ape plan Login "Reject expired sessions"
ape execute plans/Login.md
```

To choose a client, add `--agent claude`, `--agent codex` or `--agent agy`.
Close the planning session before starting execution. To continue later, run `ape resume plans/Login.md`.

| Native command | Claude Code | Codex | Antigravity |
| --- | --- | --- | --- |
| Plan | `/ape:plan` | `$ape-plan` | `/ape-agy-plan` |
| Execute in a fresh session | `/ape:execute` | `$ape-execute` | `/ape-agy-execute` |
| Handoff | `/ape:run` | `$ape-run` | `/ape-agy-run` |

Codex and Antigravity handoffs print a terminal command.
For [Antigravity](https://ekstremedia.github.io/ape/guide.html#agy), use an interactive session so you can approve delegation.

The launcher selects the model and effort. For native commands, select them
yourself and see the [foreground settings](https://ekstremedia.github.io/ape/guide.html#models).

## Development

`./ape test` runs offline checks. `./ape build` renders the default installations
under `dist/`. See [the founding plan](plans/InitialPlanForApe.md) for the release criteria.

Derived from [claude-code-plan-and-execution](https://github.com/ekstremedia/claude-code-plan-and-execution/tree/v0.7.0). [MIT](LICENSE).
