For long checks request a long initial yield. If a process yields, use
write_stdin with empty input and yield_time_ms=300000 on the same session.
Set the outer exec or wait yield long enough too. Use wait_agent with a
long timeout for agents. Prefer completion events or a scheduled wake over
short waits or sleep loops. Stay interruptible and bound log excerpts.
