#!/usr/bin/env python3
"""
launch_agent.py -- Launch a fleet agent in a new console window.

Reads fleet_config.json for agent definitions, writes PID files for
duplicate detection, and launches Claude Code CLI with the configured
effort level and model.

Usage:
    python tools/launch_agent.py researcher
    python tools/launch_agent.py builder --effort max
    python tools/launch_agent.py researcher --model claude-sonnet-4-20250514
    python tools/launch_agent.py builder --force

Can also be imported:
    from launch_agent import launch
    pid = launch("researcher", effort="high")
"""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)
FLEET_CONFIG = os.path.join(ROOT, "fleet_config.json")
PID_DIR = os.path.join(ROOT, "mesh", "pids")


def load_agents():
    """Load agent registry from fleet_config.json."""
    try:
        with open(FLEET_CONFIG, "r", encoding="utf-8") as f:
            config = json.load(f)
        agents = {}
        for name, cfg in config.get("agents", {}).items():
            agents[name] = {
                "dir": os.path.join(ROOT, cfg.get("dir", name)),
                "effort": cfg.get("effort", "high"),
                "model": cfg.get("model", ""),
                "timeout_min": cfg.get("timeout_min", 30),
            }
        return agents
    except Exception as e:
        print(f"[WARN] Could not load fleet_config.json: {e}")
        return {}


def is_agent_running(agent_name):
    """Check if agent already has a running process. Returns PID or None."""
    os.makedirs(PID_DIR, exist_ok=True)
    pid_file = os.path.join(PID_DIR, f"{agent_name}.pid")
    if not os.path.exists(pid_file):
        return None
    try:
        with open(pid_file, "r") as f:
            pid = int(f.read().strip())
        # Check if process is alive (cross-platform)
        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True, text=True, timeout=5
            )
            if str(pid) not in result.stdout:
                os.remove(pid_file)
                return None
        else:
            os.kill(pid, 0)  # signal 0 = check existence
        return pid
    except (ProcessLookupError, PermissionError, ValueError, OSError):
        try:
            os.remove(pid_file)
        except OSError:
            pass
        return None


def write_pid(agent_name, pid):
    """Write PID file for duplicate detection."""
    os.makedirs(PID_DIR, exist_ok=True)
    with open(os.path.join(PID_DIR, f"{agent_name}.pid"), "w") as f:
        f.write(str(pid))


def prompt_is_idle(prompt_path):
    """Return True if next_prompt.md is missing, empty, or a stub."""
    if not os.path.exists(prompt_path):
        return True
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
    except Exception:
        return True
    if not content:
        return True
    if content.splitlines()[0].strip().lower().startswith("# no active task"):
        return True
    return False


def launch(agent_name, effort=None, force=False, model=None):
    """Launch a fleet agent. Returns PID or None on failure."""
    agents = load_agents()
    cfg = agents.get(agent_name)
    if not cfg:
        print(f"[ERROR] Unknown agent: {agent_name}. Available: {', '.join(agents.keys())}")
        return None

    # Duplicate detection
    if not force:
        existing = is_agent_running(agent_name)
        if existing:
            print(f"[BLOCKED] {agent_name} already running (PID {existing}). Use --force to override.")
            return None

    # Prompt validation
    prompt_path = os.path.join(cfg["dir"], "next_prompt.md")
    if not force and prompt_is_idle(prompt_path):
        print(f"[BLOCKED] {agent_name}/next_prompt.md is idle or empty.")
        print(f"  Write a task to {prompt_path} first, or use --force to override.")
        return None

    effort = effort or cfg["effort"]
    if model is None:
        model = cfg.get("model", "")

    cwd = cfg["dir"]
    os.makedirs(cwd, exist_ok=True)

    # Find claude CLI
    claude_cmd = shutil.which("claude")
    if not claude_cmd:
        print("[ERROR] 'claude' CLI not found in PATH. Install: npm install -g @anthropic-ai/claude-code")
        return None

    cmd = [
        claude_cmd,
        "-p", "Read next_prompt.md and follow all instructions.",
        "--dangerously-skip-permissions",
        "--effort", effort,
        "--verbose",
    ]
    if model:
        cmd.extend(["--model", model])

    # Log file
    log_dir = os.path.join(cwd, "logs")
    os.makedirs(log_dir, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"launch_{agent_name}_{ts}.log")

    print(f"[LAUNCH] {agent_name} | effort={effort} | model={model or '(default)'} | cwd={cwd}")

    try:
        log_fh = open(log_file, "w", encoding="utf-8")
        log_fh.write(f"[LAUNCH] agent={agent_name} effort={effort} model={model or '(default)'} "
                      f"time={datetime.now(timezone.utc).isoformat()}\n")
        log_fh.flush()

        # Platform-specific: visible console on Windows, background on Unix
        kwargs = {"cwd": cwd, "stdout": log_fh, "stderr": subprocess.STDOUT}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE

        proc = subprocess.Popen(cmd, **kwargs)

        # Check for immediate death
        time.sleep(2)
        if proc.poll() is not None:
            print(f"[LAUNCH] {agent_name} died immediately (rc={proc.returncode})")
            return None

        write_pid(agent_name, proc.pid)
        print(f"[LAUNCH] {agent_name} running (PID {proc.pid})")
        print(f"[LAUNCH] Log: {log_file}")
        return proc.pid

    except Exception as e:
        print(f"[LAUNCH] {agent_name} failed: {e}")
        return None


if __name__ == "__main__":
    if len(sys.argv) < 2:
        agents = load_agents()
        print("Usage: python tools/launch_agent.py <agent> [--effort <level>] [--model <id>] [--force]")
        print(f"Agents: {', '.join(agents.keys()) if agents else '(none configured)'}")
        sys.exit(1)

    agent = sys.argv[1].lower()
    effort = None
    model = None
    force = "--force" in sys.argv

    if "--effort" in sys.argv:
        idx = sys.argv.index("--effort")
        if idx + 1 < len(sys.argv):
            effort = sys.argv[idx + 1]
    if "--model" in sys.argv:
        idx = sys.argv.index("--model")
        if idx + 1 < len(sys.argv):
            model = sys.argv[idx + 1]

    pid = launch(agent, effort=effort, force=force, model=model)
    sys.exit(0 if pid else 1)
