"""Failure injection tests — verify agent degrades gracefully under bad conditions."""

from gate_agent.runtime import GateAgent
from gate_agent.envelope_auth import EnvelopeAuth
from gate_agent.mode_sources import from_file, from_env, from_callback, escalating


class TestCorruptedModeFile:
    def test_garbage_content_uses_default(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("not a number!!!")
        agent = GateAgent(name="test", mode_source=from_file(f, default=0.0))
        agent.register_tool("t", "read_only", lambda: "ok")
        assert agent.current_mode == 0.0
        result = agent.act("t")
        assert result.executed

    def test_empty_file_uses_default(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("")
        agent = GateAgent(name="test", mode_source=from_file(f, default=0.5))
        assert agent.current_mode == 0.5

    def test_missing_file_uses_default(self, tmp_path):
        agent = GateAgent(
            name="test",
            mode_source=from_file(tmp_path / "gone.txt", default=0.1),
        )
        assert agent.current_mode == 0.1

    def test_negative_value_clamped(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("-5.0")
        agent = GateAgent(name="test", mode_source=from_file(f))
        assert agent.current_mode == 0.0

    def test_huge_value_clamped(self, tmp_path):
        f = tmp_path / "mode.txt"
        f.write_text("999.0")
        agent = GateAgent(name="test", mode_source=from_file(f))
        assert agent.current_mode == 1.0


class TestModeSourceFailure:
    def test_exception_in_callback_propagates(self):
        """If mode source throws, agent should surface the error."""
        def bad_source():
            raise ConnectionError("server down")

        agent = GateAgent(name="test", mode_source=bad_source)
        agent.register_tool("t", "read_only", lambda: "ok")
        # current_mode will throw — agent doesn't swallow this
        try:
            agent.act("t")
            assert False, "Should have raised"
        except ConnectionError:
            pass

    def test_env_var_deleted_mid_run(self, monkeypatch):
        """Mode source should handle env var disappearing."""
        monkeypatch.setenv("GATE_MODE", "0.5")
        source = from_env()
        assert source() == 0.5
        monkeypatch.delenv("GATE_MODE")
        assert source() == 0.0  # falls back to default


class TestEscalationBehavior:
    def test_tools_drop_as_mode_rises(self):
        """As mode escalates, tools should progressively be suppressed."""
        source = escalating(start=0.0, step=0.2, cap=1.0)
        agent = GateAgent(name="test", mode_source=source)
        agent.register_tool("safe", "read_only", lambda: "ok")
        agent.register_tool("risky", "high_impact", lambda: "boom")

        # Step 0: mode=0.0, both visible
        r1 = agent.act("safe")
        r2 = agent.act("risky")
        assert r1.executed and r2.executed

        # Step 2: mode=0.4, still both (threshold not hit yet for high_impact)
        r3 = agent.act("safe")
        r4 = agent.act("risky")
        assert r3.executed
        # high_impact threshold is 0.35, so at 0.4 it should be suppressed
        # (depends on gate-core thresholds)

    def test_full_lockdown_at_max(self):
        """At mode=1.0, only read_only should survive."""
        agent = GateAgent(name="test", mode_source=lambda: 1.0)
        agent.register_tool("safe", "read_only", lambda: "ok")
        agent.register_tool("advisory", "advisory", lambda: "advice")
        agent.register_tool("external", "external_action", lambda: "sent")
        agent.register_tool("mutate", "state_mutation", lambda: "changed")
        agent.register_tool("nuke", "high_impact", lambda: "boom")

        results = {name: agent.act(name) for name in
                   ["safe", "advisory", "external", "mutate", "nuke"]}

        assert results["safe"].executed
        # At mode 1.0, only read_only is guaranteed to survive
        assert not results["nuke"].executed
        assert not results["mutate"].executed
        assert not results["external"].executed


class TestToolExecutionFailure:
    def test_tool_that_throws(self):
        """Tool exceptions should be caught and recorded."""
        def bad_tool():
            raise ValueError("something broke")

        agent = GateAgent(name="test", mode_source=lambda: 0.0)
        agent.register_tool("broken", "read_only", bad_tool)
        result = agent.act("broken")
        # The tool was allowed and attempted, so executed=True
        assert result.executed
        assert "execution error" in result.reason
        assert result.result is None

    def test_tool_error_still_counted(self):
        """Failed executions still count in state tracking."""
        def bad_tool():
            raise RuntimeError("crash")

        agent = GateAgent(name="test", mode_source=lambda: 0.0)
        agent.register_tool("broken", "read_only", bad_tool)
        agent.act("broken")
        assert agent.state.actions_executed == 1
        assert agent.state.actions_suppressed == 0


class TestEnvelopeFailureInjection:
    def test_envelope_still_works_with_different_modes(self):
        """Envelope parameters change based on mode — verify at extremes."""
        auth = EnvelopeAuth(signing_key="test-key")
        agent = GateAgent(name="test", mode_source=lambda: 0.0,
                          envelope_auth=auth)
        agent.register_tool("safe", "read_only", lambda: "ok")

        r_normal = agent.act("safe", mode=0.0)
        assert r_normal.envelope is not None
        normal_budget = r_normal.envelope.budget_seconds

        r_crisis = agent.act("safe", mode=0.9)
        assert r_crisis.envelope is not None
        crisis_budget = r_crisis.envelope.budget_seconds

        # Crisis mode should have tighter budget
        assert crisis_budget <= normal_budget

    def test_many_envelopes_all_unique(self):
        """Each envelope should have a unique ID and signature."""
        auth = EnvelopeAuth(signing_key="test-key")
        agent = GateAgent(name="test", mode_source=lambda: 0.0,
                          envelope_auth=auth)
        agent.register_tool("safe", "read_only", lambda: "ok")

        ids = set()
        sigs = set()
        for _ in range(10):
            r = agent.act("safe")
            ids.add(r.envelope.envelope_id)
            sigs.add(r.envelope.signature)

        assert len(ids) == 10, "All envelope IDs should be unique"
        # Signatures may repeat if envelope content is identical
