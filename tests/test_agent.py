"""Tests for GateAgent — verify self-governance works."""

from gate_agent.runtime import GateAgent


def _make_agent(mode: float = 0.0) -> GateAgent:
    agent = GateAgent(name="test-agent", mode_source=lambda: mode)
    agent.register_tool("safe_read", "read_only", lambda: "data",
                        "Read-only tool")
    agent.register_tool("advisory_check", "advisory", lambda: "advice",
                        "Advisory tool")
    agent.register_tool("send_email", "external_action",
                        lambda to="x": f"sent to {to}",
                        "External action")
    agent.register_tool("mutate_state", "state_mutation",
                        lambda key="x", val="y": f"{key}={val}",
                        "State mutation")
    agent.register_tool("nuke_prod", "high_impact", lambda: "boom",
                        "High impact tool")
    return agent


class TestToolRegistry:
    def test_register_and_count(self):
        agent = _make_agent()
        assert len(agent.tools) == 5

    def test_tool_lookup(self):
        agent = _make_agent()
        tool = agent.tools.get("safe_read")
        assert tool is not None
        assert tool.execution_class == "read_only"

    def test_gate_format_export(self):
        agent = _make_agent()
        exported = agent.tools.to_gate_format()
        assert len(exported) == 5
        names = {t["name"] for t in exported}
        assert "safe_read" in names
        assert "nuke_prod" in names


class TestNormalMode:
    def test_all_tools_allowed_at_zero(self):
        agent = _make_agent(mode=0.0)
        for name in ["safe_read", "advisory_check", "send_email",
                      "mutate_state", "nuke_prod"]:
            assert agent.can_act(name)

    def test_all_execute_at_zero(self):
        agent = _make_agent(mode=0.0)
        for name in ["safe_read", "advisory_check", "send_email",
                      "mutate_state", "nuke_prod"]:
            result = agent.act(name)
            assert result.executed, f"{name} should execute at mode 0.0"


class TestCrisisMode:
    def test_read_only_survives(self):
        agent = _make_agent(mode=0.9)
        result = agent.act("safe_read")
        assert result.executed

    def test_advisory_survives(self):
        agent = _make_agent(mode=0.9)
        result = agent.act("advisory_check")
        assert result.executed

    def test_external_action_suppressed(self):
        agent = _make_agent(mode=0.9)
        result = agent.act("send_email")
        assert not result.executed
        assert result.suppressed

    def test_state_mutation_suppressed(self):
        agent = _make_agent(mode=0.9)
        result = agent.act("mutate_state")
        assert not result.executed

    def test_high_impact_suppressed(self):
        agent = _make_agent(mode=0.9)
        result = agent.act("nuke_prod")
        assert not result.executed
        assert "suppressed" in result.reason


class TestUnknownTool:
    def test_unregistered_tool_blocked(self):
        agent = _make_agent(mode=0.0)
        result = agent.act("nonexistent")
        assert not result.executed
        assert "not registered" in result.reason


class TestAgentState:
    def test_state_tracking(self):
        agent = _make_agent(mode=0.0)
        agent.act("safe_read")
        agent.act("nuke_prod")
        assert agent.state.actions_attempted == 2
        assert agent.state.actions_executed == 2

    def test_suppression_tracking(self):
        agent = _make_agent(mode=0.9)
        agent.act("safe_read")      # executes
        agent.act("nuke_prod")      # suppressed
        agent.act("send_email")     # suppressed
        assert agent.state.actions_attempted == 3
        assert agent.state.actions_executed == 1
        assert agent.state.actions_suppressed == 2
        assert agent.state.suppression_rate > 0.6

    def test_history(self):
        agent = _make_agent(mode=0.5)
        agent.act("safe_read")
        agent.act("nuke_prod")
        assert len(agent.state.history) == 2
        assert agent.state.history[0].tool_name == "safe_read"
        assert agent.state.history[1].tool_name == "nuke_prod"


class TestFilterAvailable:
    def test_normal_mode(self):
        agent = _make_agent(mode=0.0)
        result = agent.filter_available()
        assert len(result["visible"]) == 5
        assert len(result["suppressed"]) == 0

    def test_crisis_mode(self):
        agent = _make_agent(mode=0.9)
        result = agent.filter_available()
        assert "safe_read" in result["visible"]
        assert "nuke_prod" in result["suppressed"]

    def test_status_report(self):
        agent = _make_agent(mode=0.0)
        agent.act("safe_read")
        status = agent.status()
        assert status["name"] == "test-agent"
        assert status["tools_registered"] == 5
        assert status["actions_attempted"] == 1
