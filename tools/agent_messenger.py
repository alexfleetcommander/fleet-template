#!/usr/bin/env python3
"""
agent_messenger.py -- File-based inter-agent messaging.

Messages are JSON files written to mesh/outbox/messages/. Agents read
each other's messages from this shared directory. No external services needed.

Usage:
    python tools/agent_messenger.py --send --from researcher --to coordinator --subject "Done" --body "Task complete"
    python tools/agent_messenger.py --send --to all --subject "Status ping" --body "Report status"
    python tools/agent_messenger.py --read
    python tools/agent_messenger.py --read --filter-from researcher
    python tools/agent_messenger.py --status
"""

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MESH_DIR = ROOT / "mesh"
OUTBOX_DIR = MESH_DIR / "outbox" / "messages"
INBOX_DIR = MESH_DIR / "inbox"
PROCESSED_DIR = INBOX_DIR / "processed"
FLEET_CONFIG = ROOT / "fleet_config.json"


def ensure_dirs():
    """Create mesh directories."""
    for d in [OUTBOX_DIR, INBOX_DIR, PROCESSED_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def detect_agent():
    """Detect which agent is running based on cwd or AGENT_NAME env var."""
    env = os.environ.get("AGENT_NAME")
    if env:
        return env.lower()
    cwd = os.path.abspath(os.getcwd()).replace("\\", "/").lower()
    try:
        with open(FLEET_CONFIG, "r", encoding="utf-8") as f:
            agents = json.load(f).get("agents", {})
        for name, cfg in agents.items():
            agent_dir = cfg.get("dir", name).replace("\\", "/").lower()
            if agent_dir in cwd or f"/{name}" in cwd:
                return name
    except Exception:
        pass
    return "coordinator"


def fleet_agents():
    """Load agent names from fleet_config.json."""
    try:
        with open(FLEET_CONFIG, "r", encoding="utf-8") as f:
            return list(json.load(f).get("agents", {}).keys())
    except Exception:
        return []


def generate_id():
    """Generate a unique message ID."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"msg-{ts}-{uuid.uuid4().hex[:8]}"


def send_message(from_agent, to_agent, subject, body, msg_type="direct", priority="normal"):
    """Write a message to the outbox. Returns the message ID."""
    ensure_dirs()
    msg_id = generate_id()
    now = datetime.now(timezone.utc).isoformat()

    message = {
        "id": msg_id,
        "from": from_agent,
        "to": to_agent,
        "subject": subject,
        "body": body,
        "type": msg_type,
        "priority": priority,
        "created_at": now,
        "status": "pending",
    }

    filepath = OUTBOX_DIR / f"{msg_id}.json"
    filepath.write_text(json.dumps(message, indent=2), encoding="utf-8")

    print(f"[SENT] {msg_id}")
    print(f"  From: {from_agent} -> To: {to_agent}")
    print(f"  Subject: {subject}")
    return msg_id


def read_messages(filter_from=None, filter_to=None):
    """Read messages from the outbox. Returns list of messages."""
    ensure_dirs()
    messages = []
    for f in sorted(OUTBOX_DIR.glob("msg-*.json")):
        try:
            msg = json.loads(f.read_text(encoding="utf-8"))
            if filter_from and msg.get("from") != filter_from:
                continue
            if filter_to and msg.get("to") != filter_to:
                continue
            messages.append(msg)
        except (json.JSONDecodeError, OSError):
            continue

    if not messages:
        print("[MESSAGES] No messages found.")
    else:
        print(f"[MESSAGES] {len(messages)} message(s):")
        for msg in messages:
            flag = "!" if msg.get("priority") in ("high", "critical") else " "
            print(f"  {flag} [{msg['id']}] {msg.get('from', '?')} -> {msg.get('to', '?')} "
                  f"| {msg.get('subject', '(none)')} | {msg.get('created_at', '?')[:19]}")
    return messages


def show_status():
    """Show messaging system status."""
    ensure_dirs()
    outbox = len(list(OUTBOX_DIR.glob("msg-*.json")))
    inbox = len(list(INBOX_DIR.glob("msg-*.json")))
    processed = len(list(PROCESSED_DIR.glob("msg-*.json")))
    agents = fleet_agents()

    print("=" * 50)
    print("FLEET MESSENGER -- Status")
    print("=" * 50)
    print(f"  Agent (detected): {detect_agent()}")
    print(f"  Fleet members:    {', '.join(agents) if agents else '(none)'}")
    print(f"  Outbox:           {outbox} messages")
    print(f"  Inbox:            {inbox} unprocessed")
    print(f"  Processed:        {processed} acknowledged")
    print(f"  Mesh directory:   {MESH_DIR}")
    print("=" * 50)


def main():
    ap = argparse.ArgumentParser(description="Fleet inter-agent messaging.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--send", action="store_true", help="Send a message")
    group.add_argument("--read", action="store_true", help="Read messages")
    group.add_argument("--status", action="store_true", help="Show system status")

    ap.add_argument("--from", dest="from_agent", help="Sender agent name")
    ap.add_argument("--to", help="Recipient (or 'all' for broadcast)")
    ap.add_argument("--subject", default="(no subject)", help="Message subject")
    ap.add_argument("--body", default="", help="Message body")
    ap.add_argument("--priority", default="normal",
                    choices=["low", "normal", "high", "critical"], help="Priority level")
    ap.add_argument("--filter-from", help="Filter --read by sender")
    ap.add_argument("--filter-to", help="Filter --read by recipient")
    args = ap.parse_args()

    if args.send:
        if not args.to:
            print("[ERROR] --to is required for --send", file=sys.stderr)
            sys.exit(1)
        from_agent = args.from_agent or detect_agent()
        agents = fleet_agents()

        if args.to == "all":
            targets = [a for a in agents if a != from_agent]
            if not targets:
                print("[WARN] No other agents in fleet config.")
                return
            print(f"[BROADCAST] Sending to {len(targets)} agents")
            for target in targets:
                send_message(from_agent, target, args.subject, args.body,
                             msg_type="broadcast", priority=args.priority)
        else:
            send_message(from_agent, args.to, args.subject, args.body,
                         priority=args.priority)

    elif args.read:
        read_messages(filter_from=args.filter_from, filter_to=args.filter_to)

    elif args.status:
        show_status()


if __name__ == "__main__":
    main()
