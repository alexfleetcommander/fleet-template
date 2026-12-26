> **History, kept for the record.** This is the design of an earlier system, published on 26 April 2026 and not used since 10 November 2026. It is not maintained.

# Fleet Template

A production-ready framework for deploying autonomous AI agent fleets using Claude Code CLI.

Fork this repo, configure your agents, and launch a coordinated fleet in minutes.

## What You Get

- **Coordinator + Worker architecture** -- one agent dispatches tasks, specialist workers execute them
- **File-based mesh communication** -- agents message each other through JSON files, no external services needed
- **Per-agent task queues** -- FIFO queuing with atomic operations, crash recovery, and retry logic
- **Heartbeat monitoring** -- track agent health and cycle progress
- **Duplicate detection** -- prevents double-launching agents with PID tracking
- **Memory system** -- rules, gotchas, and operational knowledge that persist across sessions

## Architecture

```
fleet-template/
  CLAUDE.md                    # Coordinator instructions (loaded by Claude Code)
  fleet_config.json            # Agent registry: models, effort, timeouts
  agents/
    coordinator/CLAUDE.md      # Coordinator agent config
    researcher/CLAUDE.md       # Research worker config
    builder/CLAUDE.md          # Builder worker config
  tools/
    launch_agent.py            # Agent launcher with duplicate detection
    queue.py                   # Per-agent FIFO task queue
    agent_messenger.py         # Inter-agent messaging
    update_heartbeat.py        # Health monitoring
  mesh/
    config/motd.txt            # Fleet-wide message of the day
    outbox/messages/           # Mesh message transport layer
  memory/
    RULES.md                   # Non-negotiable behavioral rules
    GOTCHAS.md                 # Known failure patterns and workarounds
```

**How it works:**

1. The **coordinator** reads its instructions from `CLAUDE.md`, checks the fleet state, and dispatches tasks
2. Tasks are written to each worker's `next_prompt.md` file, then the worker is launched via `launch_agent.py`
3. Workers read their task, execute it, write output to their `workspace/` directory, and send a mesh message back
4. The coordinator picks up completion messages and routes the next step

All communication is file-based. No databases, no message brokers, no external dependencies. Just JSON files on disk with atomic write operations.

## Requirements

- **Python 3.10+** (stdlib only -- no pip install needed)
- **Claude Code CLI** (`claude`) installed and authenticated
  - Install: `npm install -g @anthropic-ai/claude-code`
  - Auth: `claude auth login`

## Quickstart

### 1. Fork and clone

```bash
git clone https://github.com/YOUR_USERNAME/fleet-template.git
cd fleet-template
```

### 2. Run setup

```bash
python setup.py
```

This creates the directory structure and initializes the fleet configuration.

### 3. Configure your fleet

Edit `fleet_config.json` to define your agents:

```json
{
  "agents": {
    "coordinator": {
      "role": "Coordinator",
      "dir": "agents/coordinator",
      "effort": "high",
      "model": "",
      "timeout_min": 30
    },
    "researcher": {
      "role": "Research",
      "dir": "agents/researcher",
      "effort": "high",
      "model": "",
      "timeout_min": 30
    }
  }
}
```

Key fields:
- `dir` -- working directory for the agent (relative to repo root)
- `effort` -- Claude reasoning effort: `low`, `medium`, `high`, or `max`
- `model` -- model override (empty string = CLI default)
- `timeout_min` -- auto-kill after N minutes (safety net)

### 4. Write a task and launch

```bash
# Write a task for the researcher
echo "Research the history of autonomous AI agents and write a summary." > agents/researcher/next_prompt.md

# Launch the researcher
python tools/launch_agent.py researcher
```

### 5. Monitor

```bash
# Check heartbeat
cat heartbeat.json

# Check queue status across all agents
python tools/queue.py --status

# Read mesh messages
python tools/agent_messenger.py --status
```

## Adding New Agents

1. Create a directory: `agents/my_agent/`
2. Write a `CLAUDE.md` in that directory with the agent's instructions
3. Add the agent to `fleet_config.json`
4. Launch: `python tools/launch_agent.py my_agent`

Use the existing `researcher` and `builder` configs as templates.

## Tools Reference

| Tool | Purpose | Example |
|------|---------|---------|
| `launch_agent.py` | Launch an agent session | `python tools/launch_agent.py researcher` |
| `queue.py` | Manage task queues | `python tools/queue.py --enqueue researcher --prompt "Do X"` |
| `agent_messenger.py` | Send inter-agent messages | `python tools/agent_messenger.py --send --to coordinator --subject "Done" --body "Task complete"` |
| `update_heartbeat.py` | Update health status | `python tools/update_heartbeat.py --cycle 1 --task "Processing"` |

## Design Principles

- **File-based everything** -- no external services, no databases, no network dependencies
- **Atomic operations** -- temp file + rename for crash-safe writes
- **Defensive duplication** -- PID files prevent double-launches
- **Memory persists** -- rules and gotchas survive session boundaries
- **Agents are stateless** -- all state lives in files, agents can crash and restart cleanly

## Origin

Extracted from a production fleet running 8+ specialist agents coordinated by a central AI. Battle-tested patterns for autonomous multi-agent coordination using Claude Code CLI.

## License

MIT
