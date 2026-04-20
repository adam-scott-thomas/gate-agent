"""Tests for envelope-based authorization in the agent."""

from gate_agent.runtime import GateAgent
from gate_agent.envelope_auth import EnvelopeAuth


def _make_agent_with_auth(mode: float = 0.0) -> GateAgent:
    auth = EnvelopeAuth(signing_key="test-key", context_id="test")
    agent = GateAgent(
        name="test-agent",
        mode_source=lambda: mode,
        envelope_auth=auth,
    )
    agent.register_tool("safe_read", "read_only", lambda: "data")
    agent.register_tool("nuke_prod", "high_impact", lambda: "boom")
    return agent


class TestEnvelopeOnAction:
    def test_envelope_attached_on_success(self):
        agent = _make_agent_with_auth(mode=0.0)
        result = agent.act("safe_read")
        assert result.executed
        assert result.envelope is not None
        assert result.envelope.tool_name == "safe_read"
        assert result.envelope.verified

    def test_envelope_has_signature(self):
        agent = _make_agent_with_auth(mode=0.0)
        result = agent.act("safe_read")
        assert result.envelope.signature
        assert len(result.envelope.signature) > 10

    def test_no_envelope_on_suppressed(self):
        agent = _make_agent_with_auth(mode=0.9)
        result = agent.act("nuke_prod")
        assert not result.executed
        # Suppressed before envelope is built
        assert result.envelope is None

    def test_envelope_count_tracks(self):
        agent = _make_agent_with_auth(mode=0.0)
        agent.act("safe_read")
        agent.act("safe_read")
        assert agent._envelope_auth.envelope_count == 2

    def test_envelope_records_mode(self):
        agent = _make_agent_with_auth(mode=0.3)
        result = agent.act("safe_read")
        assert result.envelope.mode == 0.3


class TestWithoutAuth:
    def test_no_envelope_when_auth_disabled(self):
        agent = GateAgent(name="no-auth", mode_source=lambda: 0.0)
        agent.register_tool("tool", "read_only", lambda: "ok")
        result = agent.act("tool")
        assert result.executed
        assert result.envelope is None
