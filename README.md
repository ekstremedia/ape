# <img src="docs/ape.svg" alt="" width="40" align="absmiddle"> ape

Agent Plan and Execute for Claude Code and Codex.

Write a plan with a strong model. Start a fresh session on a smaller model
to delegate each phase, run tests and request independent review.
The plan stays in your repository, so you can switch clients between phases.

[Quick start](https://ekstremedia.github.io/ape/) · [Guide](https://ekstremedia.github.io/ape/guide.html) · [Model defaults](core/roles.toml)

**Preview.** Review the plan before running it. The agents work in your
checkout with your client's permissions. Keep a backup of uncommitted work.

## Install

Use macOS or Linux, Git, Python 3.11+ and a signed-in Claude Code or Codex CLI.
Check `command -v ape` first. If another tool owns that name, use a dedicated
shell for this workflow.

```sh
git clone https://github.com/ekstremedia/ape.git ~/.ape/src
export PATH="$HOME/.ape/src:$PATH"
ape install
ape doctor
```

Add the export to your shell profile. Installation writes user-level skills
and agents for detected clients. Use `--agent claude` or `--agent codex` to
select one, or `--local` to target the current Git project.

## Try it

From a project you trust, run the commands one at a time.

```sh
ape plan Login "Reject expired sessions" --agent claude
ape execute plans/Login.md --agent claude
```

Use `--agent codex` for either step. Close the planning session before
starting execution. To continue later, run `ape resume plans/Login.md`.

| Native command | Claude Code | Codex |
| --- | --- | --- |
| Plan | `/ape:plan` | `$ape-plan` |
| Execute in a fresh session | `/ape:execute` | `$ape-execute` |
| Handoff | `/ape:run` | `$ape-run` prints the launch command |

The launcher selects the model and effort. For native commands, select them
yourself and see the [foreground settings](https://ekstremedia.github.io/ape/guide.html#models).

## Development

`./ape test` runs offline checks. `./ape build` renders the default installations
under `dist/`. See [the founding plan](plans/InitialPlanForApe.md) for the release criteria.

Derived from [claude-code-plan-and-execution](https://github.com/ekstremedia/claude-code-plan-and-execution/tree/v0.7.0). [MIT](LICENSE).
