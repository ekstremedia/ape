Plan in a normal Claude session with plan mode off. Expect {{model}} at {{effort}}.
If the session differs, explain the mismatch before research. Use foreground
Agent calls. If background returns would change model, restart Claude with
CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1.
Handoff: clear context, select {{executor}}, then /execute-plan <path>.
Alternatively use /run-plan <path> from this session.

Request: $ARGUMENTS
