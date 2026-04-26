#!/usr/bin/env python3
"""
queue.py -- Per-agent FIFO task queue.

Architecture:
    <agent_dir>/queue/              -- pending items (FIFO by filename)
    <agent_dir>/queue/processing/   -- claimed by agent, in progress
    <agent_dir>/queue/done/         -- completed
    <agent_dir>/queue/failed/       -- retries exhausted

Atomic writes via tmp file + os.replace (safe on NTFS and ext4).

Usage:
    python tools/queue.py --enqueue researcher --prompt "Research topic X"
    python tools/queue.py --enqueue builder --producer coordinator --prompt "Build Y"
    python tools/queue.py --list researcher
    python tools/queue.py --status
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLEET_CONFIG = ROOT / "fleet_config.json"
MAX_RETRIES = 3


def _fleet_agents():
    """Load agent names from fleet_config.json."""
    try:
        with open(FLEET_CONFIG, "r", encoding="utf-8") as f:
            return list(json.load(f).get("agents", {}).keys())
    except Exception:
        return []


def _agent_dir(agent):
    """Resolve agent directory from fleet_config.json."""
    try:
        with open(FLEET_CONFIG, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        agent_cfg = cfg.get("agents", {}).get(agent, {})
        return ROOT / agent_cfg.get("dir", agent)
    except Exception:
        return ROOT / agent


def queue_dir(agent):
    return _agent_dir(agent) / "queue"

def processing_dir(agent):
    return queue_dir(agent) / "processing"

def done_dir(agent):
    return queue_dir(agent) / "done"

def failed_dir(agent):
    return queue_dir(agent) / "failed"


def ensure_dirs(agent):
    """Create queue directories for an agent."""
    for d in (queue_dir(agent), processing_dir(agent), done_dir(agent), failed_dir(agent)):
        d.mkdir(parents=True, exist_ok=True)


def _atomic_write(path, data):
    """Write JSON atomically via tmp + rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.tmp"
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def enqueue(agent, producer, prompt, context=None):
    """Add a task to an agent's queue. Returns the file path."""
    ensure_dirs(agent)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    short_id = uuid.uuid4().hex[:6]
    name = f"{ts}_{producer}_{short_id}.json"
    path = queue_dir(agent) / name
    item = {
        "agent": agent,
        "producer": producer,
        "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "prompt_body": prompt,
        "context": context or {},
        "retries": 0,
    }
    _atomic_write(path, item)
    return path


def claim_next(agent):
    """Atomically claim the oldest pending item. Returns (path, data) or None."""
    ensure_dirs(agent)
    pending = sorted(p for p in queue_dir(agent).glob("*.json") if p.is_file())
    for candidate in pending:
        target = processing_dir(agent) / candidate.name
        try:
            os.replace(candidate, target)
        except (FileNotFoundError, OSError):
            continue
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            return target, data
        except Exception:
            # Corrupt -- move to failed
            try:
                os.replace(target, failed_dir(agent) / target.name)
            except Exception:
                pass
    return None


def mark_done(agent, item_path):
    """Move a processing item to done/."""
    ensure_dirs(agent)
    target = done_dir(agent) / Path(item_path).name
    try:
        os.replace(item_path, target)
        return target
    except FileNotFoundError:
        return None


def _count_json(d):
    """Count .json files in a directory."""
    if not d.exists():
        return 0
    return len(list(d.glob("*.json")))


def cli_list(agent):
    """Print queue contents for an agent."""
    ensure_dirs(agent)
    print(f"[QUEUE] {agent}")
    for label, d in [("pending", queue_dir(agent)), ("processing", processing_dir(agent)),
                     ("done", done_dir(agent)), ("failed", failed_dir(agent))]:
        items = sorted(d.glob("*.json")) if d.exists() else []
        print(f"  {label}: {len(items)}")
        for p in items[:10]:
            print(f"    {p.name}")
        if len(items) > 10:
            print(f"    ... ({len(items) - 10} more)")


def cli_status():
    """Print queue summary across all agents."""
    agents = _fleet_agents()
    if not agents:
        print("[QUEUE] No agents found in fleet_config.json")
        return
    print(f"[QUEUE] Fleet status ({len(agents)} agents)")
    print(f"  {'agent':<16} {'pending':>7} {'processing':>10} {'done':>6} {'failed':>6}")
    print(f"  {'-'*16} {'-'*7} {'-'*10} {'-'*6} {'-'*6}")
    for a in agents:
        ensure_dirs(a)
        print(f"  {a:<16} {_count_json(queue_dir(a)):>7} {_count_json(processing_dir(a)):>10} "
              f"{_count_json(done_dir(a)):>6} {_count_json(failed_dir(a)):>6}")


def main():
    ap = argparse.ArgumentParser(description="Per-agent FIFO task queue.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--enqueue", metavar="AGENT", help="Enqueue a task for AGENT")
    group.add_argument("--list", metavar="AGENT", help="List queue for AGENT")
    group.add_argument("--status", action="store_true", help="Fleet-wide queue summary")
    group.add_argument("--init", action="store_true", help="Create queue dirs for all agents")

    ap.add_argument("--producer", default="manual", help="Producer name (for --enqueue)")
    ap.add_argument("--prompt", default="", help="Task prompt text (for --enqueue)")
    ap.add_argument("--context", default="", help="Optional JSON context (for --enqueue)")
    args = ap.parse_args()

    if args.status:
        cli_status()
    elif args.init:
        agents = _fleet_agents()
        for a in agents:
            ensure_dirs(a)
        print(f"[QUEUE] Initialized dirs for {len(agents)} agents: {', '.join(agents)}")
    elif args.list:
        cli_list(args.list)
    elif args.enqueue:
        if not args.prompt:
            print("[ERROR] --prompt is required for --enqueue", file=sys.stderr)
            sys.exit(2)
        context = {}
        if args.context:
            try:
                context = json.loads(args.context)
            except json.JSONDecodeError as e:
                print(f"[ERROR] Invalid --context JSON: {e}", file=sys.stderr)
                sys.exit(2)
        path = enqueue(args.enqueue, args.producer, args.prompt, context)
        print(f"[QUEUE] Enqueued for {args.enqueue}: {path.name}")


if __name__ == "__main__":
    main()
