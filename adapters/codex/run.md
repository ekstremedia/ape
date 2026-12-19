Ask for the plan path if missing.

If this conversation drafted or revised the proposed work in this plan,
or the user asks for handoff instructions, show the following command
for a fresh {{executor}} session and stop:
$execute-plan <path>

Otherwise execute or resume the plan in this session, including on the
first message. Do not ask the user to confirm freshness. Read
{{execute_skill}} and follow its full procedure with the original arguments.
If the skill is missing, stop and report its path.
