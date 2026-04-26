# Technical Gotchas

> **Known failure patterns and their workarounds.**
> Check this file BEFORE retrying anything that failed. Rule 1: Memory First.
>
> Format: Number | Gotcha description | Workaround
> Add new entries at the bottom. Never remove entries -- they are institutional memory.

## All Gotchas

| # | Gotcha | Workaround |
|---|--------|-----------|
| 1 | Agent sessions have no memory of previous runs | Write ALL context into `next_prompt.md`. The agent only knows what you tell it in the prompt. Never assume it remembers anything. |
| 2 | `next_prompt.md` must contain a real task before launch | `launch_agent.py` refuses to start if the prompt is empty or a stub. Write the task FIRST, then launch. |
| 3 | Mesh messages accumulate and are never cleaned automatically | Periodically clear `mesh/outbox/messages/` of old messages. They are ephemeral communication, not permanent records. |
