"""Pluggable mode signal sources for the agent runtime.

The agent needs a threat mode signal (0.0-1.0) to govern itself.
These sources provide that signal from various backends.

Usage:
    agent = GateAgent(name="bot", mode_source=from_env())
    agent = GateAgent(name="bot", mode_source=from_file("/tmp/mode.txt"))
    agent = GateAgent(name="bot", mode_source=from_server("http://localhost:8900/api/v1"))
    agent = GateAgent(name="bot", mode_source=from_static(0.5))
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

ModeSource = Callable[[], float]


def from_static(mode: float) -> ModeSource:
    """Fixed mode signal — useful for testing."""
    def _source() -> float:
        return mode
    return _source


def from_env(var: str = "GATE_MODE", default: float = 0.0) -> ModeSource:
    """Read mode from an environment variable.

    Set GATE_MODE=0.7 to put the agent in elevated mode.
    Reads fresh on every call so mode can change at runtime.
    """
    def _source() -> float:
        raw = os.environ.get(var, "")
        if not raw:
            return default
        try:
            val = float(raw)
            return max(0.0, min(1.0, val))
        except ValueError:
            return default
    return _source


def from_file(path: str | Path, default: float = 0.0) -> ModeSource:
    """Read mode from a file (single float value).

    Write 0.85 to the file to change mode. Reads fresh on every call.
    Useful for external scripts/cron jobs that update threat level.
    """
    p = Path(path)

    def _source() -> float:
        try:
            raw = p.read_text().strip()
            val = float(raw)
            return max(0.0, min(1.0, val))
        except (FileNotFoundError, ValueError):
            return default
    return _source


def from_server(server_url: str = "http://localhost:8900/api/v1",
                timeout: float = 3.0,
                default: float = 0.0) -> ModeSource:
    """Read mode from the last filter operation on gate-server.

    Pulls the most recent entry from /mode/history and returns its mode.
    Falls back to default if server is unreachable.
    """
    import httpx

    def _source() -> float:
        try:
            resp = httpx.get(f"{server_url}/mode/history", timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                entries = data.get("entries", [])
                if entries:
                    return entries[-1].get("mode", default)
            return default
        except Exception:
            return default
    return _source


def from_callback(fn: Callable[[], float]) -> ModeSource:
    """Wrap any callable as a mode source."""
    return fn


def escalating(start: float = 0.0, step: float = 0.1, cap: float = 1.0) -> ModeSource:
    """Mode that increases on every read — useful for testing escalation.

    Each time the agent checks mode, it's higher than last time.
    """
    state = {"current": start}

    def _source() -> float:
        val = state["current"]
        state["current"] = min(cap, val + step)
        return val
    return _source
