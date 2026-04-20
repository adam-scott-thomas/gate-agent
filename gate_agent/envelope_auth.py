"""Envelope-based authorization for agent actions.

Before executing a tool, the agent can build an authorization envelope
that cryptographically binds the tool, mode, and execution constraints.
After execution, the envelope serves as an audit trail.

Usage:
    auth = EnvelopeAuth(signing_key="my-key")
    agent = GateAgent(name="bot", envelope_auth=auth)

    # Now every act() call builds and verifies an envelope
    result = agent.act("read_logs")  # envelope is in result.envelope
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from maelstrom_gate import Gate, Tool
from maelstrom_gate.envelope import (
    AuthorizationEnvelope,
    build_envelope,
    verify_envelope,
)


@dataclass
class EnvelopeRecord:
    """Record of an envelope built for an action."""
    envelope_id: str
    tool_name: str
    mode: float
    context_id: str
    budget_seconds: float
    max_tool_calls: int
    execution_mode: str
    branching: str
    signature: str
    verified: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "envelope_id": self.envelope_id,
            "tool_name": self.tool_name,
            "mode": self.mode,
            "context_id": self.context_id,
            "budget_seconds": self.budget_seconds,
            "max_tool_calls": self.max_tool_calls,
            "execution_mode": self.execution_mode,
            "branching": self.branching,
            "signature": self.signature,
            "verified": self.verified,
        }


class EnvelopeAuth:
    """Envelope-based authorization layer for the agent.

    Builds and immediately verifies an envelope before every tool execution.
    Stores the envelope record in the ActionResult for audit trail.
    """

    def __init__(self, signing_key: str = "gate-agent-key",
                 context_id: str = "gate-agent"):
        self.signing_key = signing_key
        self.context_id = context_id
        self._envelopes: list[EnvelopeRecord] = []

    def authorize(self, tool: Tool, mode: float,
                  gate: Gate) -> EnvelopeRecord | None:
        """Build and verify an envelope for the given tool at the given mode.

        Returns EnvelopeRecord if authorized, None if verification fails.
        """
        try:
            env = build_envelope(
                tool=tool,
                mode=mode,
                context_id=self.context_id,
                signing_key=self.signing_key,
            )
            verified = verify_envelope(env, self.signing_key)

            record = EnvelopeRecord(
                envelope_id=env.envelope_id,
                tool_name=env.tool_name,
                mode=mode,
                context_id=env.context_id,
                budget_seconds=env.budget_seconds,
                max_tool_calls=env.max_tool_calls,
                execution_mode=env.execution_mode,
                branching=env.branching,
                signature=env.signature,
                verified=verified,
            )
            self._envelopes.append(record)
            return record if verified else None
        except Exception:
            return None

    @property
    def envelope_count(self) -> int:
        return len(self._envelopes)

    @property
    def all_envelopes(self) -> list[EnvelopeRecord]:
        return list(self._envelopes)
