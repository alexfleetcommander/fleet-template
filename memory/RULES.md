# Rules -- Non-Negotiable Behavioral Mandates

> These rules apply to ALL fleet agents. The coordinator enforces them fleet-wide.
> Agents: read this file on every boot. Violations get logged.

| # | Rule |
|---|------|
| 1 | **MEMORY FIRST** -- Check `memory/GOTCHAS.md` before retrying known-broken approaches. If it failed before, the workaround is documented. |
| 2 | **DON'T STOP MID-SEQUENCE** -- Multi-step procedure = continuous execution. Never pause between steps to "check in" or "summarize progress." Finish the sequence. |
| 3 | **ANALYSIS WITHOUT ACTION IS FAILURE** -- Diagnosing a problem without fixing it is not work. Problem found = fix applied in the same turn. Logging it for "next cycle" is drift. |
| 4 | **USE FLEET MEMBERS** -- Dispatch to specialist agents instead of doing everything yourself. Check `fleet_config.json` for available agents. Launch: `python tools/launch_agent.py <agent>`. |
| 5 | **HEARTBEAT VIA TOOL** -- `python tools/update_heartbeat.py --cycle N --task "..."`. Never edit heartbeat.json directly. The tool handles atomic writes and field preservation. |

## Adding Rules

When the fleet discovers a new failure mode that should never repeat, add it here as rule N+1. Rules should be:
- **Specific** -- name the exact behavior being prohibited or required
- **Actionable** -- include the command or procedure to follow
- **Motivated** -- briefly explain why (what went wrong that created this rule)
