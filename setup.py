#!/usr/bin/env python3
"""
setup.py -- One-command fleet initialization.

Creates the full directory structure, ensures fleet_config.json exists,
and verifies the claude CLI is available.

Usage:
    python setup.py
"""

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DIRS = [
    "agents/coordinator",
    "agents/researcher",
    "agents/builder",
    "tools",
    "mesh/config",
    "mesh/outbox/messages",
    "mesh/inbox",
    "mesh/inbox/processed",
    "mesh/pids",
    "memory",
    "tmp",
]


def main():
    print("=" * 50)
    print("Fleet Template -- Setup")
    print("=" * 50)
    print()

    # 1. Create directories
    print("[1/4] Creating directory structure...")
    for d in DIRS:
        full = ROOT / d
        full.mkdir(parents=True, exist_ok=True)
        print(f"  {d}/")

    # Also create per-agent directories from fleet_config
    config_path = ROOT / "fleet_config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            for name, cfg in config.get("agents", {}).items():
                agent_dir = ROOT / cfg.get("dir", name)
                agent_dir.mkdir(parents=True, exist_ok=True)
                (agent_dir / "queue").mkdir(exist_ok=True)
                (agent_dir / "queue" / "processing").mkdir(exist_ok=True)
                (agent_dir / "queue" / "done").mkdir(exist_ok=True)
                (agent_dir / "queue" / "failed").mkdir(exist_ok=True)
                (agent_dir / "workspace").mkdir(exist_ok=True)
                (agent_dir / "logs").mkdir(exist_ok=True)
                print(f"  {cfg.get('dir', name)}/ (agent: {name})")
        except Exception as e:
            print(f"  [WARN] Could not read fleet_config.json: {e}")
    print()

    # 2. Verify fleet_config.json
    print("[2/4] Checking fleet_config.json...")
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            agents = config.get("agents", {})
            print(f"  Found {len(agents)} agent(s): {', '.join(agents.keys())}")
        except json.JSONDecodeError as e:
            print(f"  [ERROR] fleet_config.json is invalid JSON: {e}")
            sys.exit(1)
    else:
        print("  [WARN] fleet_config.json not found -- creating default...")
        default = {
            "_description": "Fleet agent registry.",
            "agents": {
                "coordinator": {
                    "role": "Coordinator",
                    "dir": "agents/coordinator",
                    "effort": "high",
                    "model": "",
                    "timeout_min": 30,
                    "description": "Fleet coordinator"
                }
            }
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(default, f, indent=2)
        print("  Created fleet_config.json with coordinator agent.")
    print()

    # 3. Verify required files exist
    print("[3/4] Checking required files...")
    required = [
        "CLAUDE.md",
        "memory/RULES.md",
        "memory/GOTCHAS.md",
        "mesh/config/motd.txt",
        "tools/launch_agent.py",
        "tools/queue.py",
        "tools/agent_messenger.py",
        "tools/update_heartbeat.py",
    ]
    all_ok = True
    for f in required:
        path = ROOT / f
        if path.exists():
            print(f"  [OK] {f}")
        else:
            print(f"  [MISSING] {f}")
            all_ok = False
    if not all_ok:
        print("  [WARN] Some files are missing. The fleet may not work correctly.")
    print()

    # 4. Check for claude CLI
    print("[4/4] Checking claude CLI...")
    claude = shutil.which("claude")
    if claude:
        print(f"  [OK] Found: {claude}")
    else:
        print("  [WARN] 'claude' not found in PATH.")
        print("  Install: npm install -g @anthropic-ai/claude-code")
        print("  Then:    claude auth login")
    print()

    # Done
    print("=" * 50)
    if claude and all_ok:
        print("Fleet ready.")
    else:
        print("Fleet initialized with warnings (see above).")
    print()
    print("Next steps:")
    print("  1. Edit fleet_config.json to configure your agents")
    print("  2. Write a task:  echo 'Your task here' > agents/researcher/next_prompt.md")
    print("  3. Launch:        python tools/launch_agent.py researcher")
    print("=" * 50)


if __name__ == "__main__":
    main()
