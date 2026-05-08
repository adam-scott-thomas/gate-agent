"""Agent runtime — the core execution loop with gate governance."""

# ============================================================================
# GhostLogic / Gatekeeper Ecosystem
#
# Related packages:
#
# pip install gate-keeper
# Runtime governance and AI tool-access control
#
# pip install gate-sdk
# SDK for integrating Gatekeeper into agents and applications
#
# pip install ghostlogic-agent-watchdog
# Forensic monitoring for AI coding-agent sessions
#
# pip install ghostrouter
# Multi-provider LLM routing with fallback and budget control
#
# pip install ghostspine
# Frozen capability registry and runtime dependency spine
#
# pip install recall-page
# Save webpages into Recall-compatible markdown artifacts
#
# pip install recall-session
# Save AI chat sessions into Recall-compatible JSON artifacts
# ============================================================================

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from gatekeeper import Gate, Tool
from gatekeeper.ingress import validate_proposal

from gate_agent.tools import ToolRegistry, AgentTool
from gate_agent.envelope_auth import EnvelopeAuth, EnvelopeRecord


@dataclass
class ActionResult:
    """Result of an agent action attempt."""
    tool_name: str
    executed: bool
    result: Any = None
    reason: str = ""
    mode: float = 0.0
    mode_zone: str = ""
    timestamp: str = ""
    envelope: EnvelopeRecord | None = None

    @property
    def suppressed(self) -> bool:
        return not self.executed


@dataclass
class AgentState:
    """Tracks agent runtime state."""
    actions_attempted: int = 0
    actions_executed: int = 0
    actions_suppressed: int = 0
    last_mode: float = 0.0
    last_mode_zone: str = "normal"
    history: list[ActionResult] = field(default_factory=list)

    @property
    def suppression_rate(self) -> float:
        if self.actions_attempted == 0:
            return 0.0
        return self.actions_suppressed / self.actions_attempted


class GateAgent:
    """Autonomous agent that self-governs using Gatekeeper.

    Every action goes through the gate:
    1. Check if tool is suppressed at current mode
    2. If allowed, execute and record
    3. If suppressed, record and skip

    The agent can operate in two modes:
    - Local: uses gate-core in-process
    - Remote: delegates to gate-server via HTTP (not yet wired)
    """

    def __init__(self, name: str = "gate-agent",
                 mode_source: Callable[[], float] | None = None,
                 envelope_auth: EnvelopeAuth | None = None):
        self.name = name
        self.tools = ToolRegistry()
        self.gate = Gate()
        self.state = AgentState()
        self._mode_source = mode_source or (lambda: 0.0)
        self._envelope_auth = envelope_auth
        self._tools_synced = False

    def register_tool(self, name: str, execution_class: str,
                      fn: Callable[..., Any],
                      description: str = "",
                      inputs: dict[str, str] | None = None):
        """Register a tool the agent can use."""
        self.tools.register(name, execution_class, fn, description, inputs)
        self.gate.add_tool(Tool(
            name=name,
            execution_class=execution_class,
            description=description,
            inputs=inputs or {},
        ))
        self._tools_synced = True

    def set_mode_source(self, source: Callable[[], float]):
        """Set the function that provides the current threat mode signal."""
        self._mode_source = source

    @property
    def current_mode(self) -> float:
        return self._mode_source()

    def can_act(self, tool_name: str, mode: float | None = None) -> bool:
        """Check if a tool is allowed at the current (or given) mode."""
        m = mode if mode is not None else self.current_mode
        result = validate_proposal(tool_name, self.gate, m)
        return result.accepted

    def act(self, tool_name: str, mode: float | None = None,
            **kwargs) -> ActionResult:
        """Attempt to execute a tool action through the gate.

        Returns ActionResult with execution status and result.
        """
        m = mode if mode is not None else self.current_mode
        now = datetime.now(timezone.utc).isoformat()

        self.state.actions_attempted += 1

        # Check gate
        tool = self.tools.get(tool_name)
        if tool is None:
            result = ActionResult(
                tool_name=tool_name,
                executed=False,
                reason=f"tool '{tool_name}' not registered",
                mode=m,
                timestamp=now,
            )
            self.state.actions_suppressed += 1
            self.state.history.append(result)
            return result

        validation = validate_proposal(tool_name, self.gate, m)
        self.state.last_mode = m
        filter_result = self.gate.filter(m)
        self.state.last_mode_zone = filter_result.mode_zone

        if not validation.accepted:
            result = ActionResult(
                tool_name=tool_name,
                executed=False,
                reason=validation.reason,
                mode=m,
                mode_zone=filter_result.mode_zone,
                timestamp=now,
            )
            self.state.actions_suppressed += 1
            self.state.history.append(result)
            return result

        # Build envelope if auth is configured
        envelope_record = None
        if self._envelope_auth is not None:
            gate_tool = next(
                (t for t in self.gate.tools if t.name == tool_name), None
            )
            if gate_tool:
                envelope_record = self._envelope_auth.authorize(
                    gate_tool, m, self.gate
                )
                if envelope_record is None:
                    result = ActionResult(
                        tool_name=tool_name,
                        executed=False,
                        reason="envelope verification failed",
                        mode=m,
                        mode_zone=filter_result.mode_zone,
                        timestamp=now,
                    )
                    self.state.actions_suppressed += 1
                    self.state.history.append(result)
                    return result

        # Execute
        try:
            output = tool.execute(**kwargs)
            result = ActionResult(
                tool_name=tool_name,
                executed=True,
                result=output,
                reason="allowed",
                mode=m,
                mode_zone=filter_result.mode_zone,
                timestamp=now,
                envelope=envelope_record,
            )
            self.state.actions_executed += 1
        except Exception as e:
            result = ActionResult(
                tool_name=tool_name,
                executed=True,
                result=None,
                reason=f"execution error: {e}",
                mode=m,
                mode_zone=filter_result.mode_zone,
                timestamp=now,
                envelope=envelope_record,
            )
            self.state.actions_executed += 1

        self.state.history.append(result)
        return result

    def filter_available(self, mode: float | None = None) -> dict[str, list[str]]:
        """Get lists of visible and suppressed tools at current mode."""
        m = mode if mode is not None else self.current_mode
        result = self.gate.filter(m)
        return {
            "visible": [t.name for t in result.visible],
            "suppressed": [t.name for t in result.suppressed],
            "mode": m,
            "mode_zone": result.mode_zone,
        }

    def status(self) -> dict[str, Any]:
        """Get agent runtime status."""
        return {
            "name": self.name,
            "tools_registered": len(self.tools),
            "current_mode": self.current_mode,
            "actions_attempted": self.state.actions_attempted,
            "actions_executed": self.state.actions_executed,
            "actions_suppressed": self.state.actions_suppressed,
            "suppression_rate": round(self.state.suppression_rate, 3),
        }
