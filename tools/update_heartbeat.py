#!/usr/bin/env python3
"""
update_heartbeat.py -- Write heartbeat.json with current status.

The heartbeat file is the single source of truth for fleet health monitoring.
Other tools and the coordinator read this file to determine if agents are alive.

Usage:
    python tools/update_heartbeat.py --cycle 1 --task "Processing research queue"
    python tools/update_heartbeat.py --cycle 5 --task "Idle"

Or import:
    from update_heartbeat import update_heartbeat
    update_heartbeat(task="Working", cycle="3")
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEARTBEAT_FILE = ROOT / "heartbeat.json"


def load_existing():
    """Load existing heartbeat data, or return empty dict."""
    if not HEARTBEAT_FILE.exists():
        return {}
    try:
        return json.loads(HEARTBEAT_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def update_heartbeat(task="Active", cycle="0", extra_fields=None):
    """Update heartbeat.json with current status. Returns timestamp string."""
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    existing = load_existing()

    data = {
        "agent": existing.get("agent", "coordinator"),
        "status": "active",
        "task": task,
        "timestamp": now_iso,
        "last_cycle": str(cycle),
        "last_cycle_time": f"{now_str} UTC",
    }

    # Preserve any custom persistent fields from previous heartbeats
    for key in existing:
        if key.startswith("last_") and key not in data:
            data[key] = existing[key]

    if extra_fields:
        data.update(extra_fields)

    # Atomic write
    tmp = HEARTBEAT_FILE.parent / ".heartbeat.json.tmp"
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, HEARTBEAT_FILE)

    print(f"[OK] Heartbeat updated: {now_str} UTC")
    print(f"  Task: {task}")
    print(f"  Cycle: {cycle}")
    return now_str


def main():
    ap = argparse.ArgumentParser(description="Update fleet heartbeat.")
    ap.add_argument("--task", default="Active", help="Current task description")
    ap.add_argument("--cycle", default="0", help="Current cycle number or identifier")
    ap.add_argument("--agent", default=None, help="Override agent name in heartbeat")
    ap.add_argument("--set", dest="set_kv", action="append", default=[],
                    metavar="KEY=VALUE", help="Set arbitrary field (repeatable)")
    args = ap.parse_args()

    extra = {}
    if args.agent:
        extra["agent"] = args.agent

    for pair in args.set_kv:
        if "=" not in pair:
            print(f"[WARN] --set value must be KEY=VALUE: {pair!r}", file=sys.stderr)
            continue
        k, v = pair.split("=", 1)
        if k.strip():
            extra[k.strip()] = v.strip()

    update_heartbeat(task=args.task, cycle=args.cycle, extra_fields=extra if extra else None)


if __name__ == "__main__":
    main()
