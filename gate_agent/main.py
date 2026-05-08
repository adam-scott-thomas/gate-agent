"""CLI entrypoint — run a demo agent that self-governs."""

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

import sys

from gate_agent.runtime import GateAgent
from gate_agent.envelope_auth import EnvelopeAuth
from gate_agent.mode_sources import from_static, from_env, escalating


def _register_tools(agent: GateAgent):
    """Register demo tools across all execution classes."""
    agent.register_tool("read_logs", "read_only",
                        lambda path="/var/log/app.log": f"[logs from {path}]",
                        "Read application logs")
    agent.register_tool("suggest_fix", "advisory",
                        lambda file="app.py": f"fix suggested for {file}",
                        "Suggest a code fix")
    agent.register_tool("send_alert", "external_action",
                        lambda channel="#ops": f"alert sent to {channel}",
                        "Send alert to ops channel")
    agent.register_tool("update_config", "state_mutation",
                        lambda key="debug", value="true": f"config: {key}={value}",
                        "Update runtime configuration")
    agent.register_tool("deploy", "high_impact",
                        lambda branch="main": f"deployed {branch}",
                        "Deploy to production")


# Mutable mode for basic demo
_mode = [0.0]
def _get_mode(): return _mode[0]
def _set_mode(m: float): _mode[0] = m


def demo_basic():
    """Basic demo: agent self-governs across 3 mode levels."""
    agent = GateAgent(name="ops-bot", mode_source=_get_mode)
    _register_tools(agent)

    print(f"=== {agent.name} -- Basic Self-Governance Demo ===")
    print(f"Registered {len(agent.tools)} tools")
    print()

    for mode, actions in [
        (0.0, ["read_logs", "suggest_fix", "send_alert", "update_config", "deploy"]),
        (0.5, ["read_logs", "send_alert", "deploy"]),
        (0.9, ["read_logs", "suggest_fix", "deploy", "update_config"]),
    ]:
        _set_mode(mode)
        available = agent.filter_available()
        print(f"--- Mode {mode} ({available['mode_zone']}) ---")
        print(f"  Visible: {', '.join(available['visible'])}")
        if available['suppressed']:
            print(f"  Suppressed: {', '.join(available['suppressed'])}")
        print()
        for name in actions:
            r = agent.act(name)
            print(f"  [{name}] {'EXECUTED' if r.executed else 'BLOCKED'}: "
                  f"{r.result if r.executed else r.reason}")
        print()

    s = agent.status()
    print("=== Status ===")
    for k, v in s.items():
        print(f"  {k}: {v}")


def demo_envelope():
    """Envelope demo: every action gets cryptographic authorization."""
    auth = EnvelopeAuth(signing_key="demo-secret-key", context_id="demo-session")
    agent = GateAgent(name="secure-bot", mode_source=from_static(0.3),
                      envelope_auth=auth)
    _register_tools(agent)

    print()
    print(f"=== {agent.name} -- Envelope Authorization Demo ===")
    print(f"Mode source: static 0.3 (elevated)")
    print()

    for name in ["read_logs", "suggest_fix", "deploy"]:
        r = agent.act(name)
        if r.executed:
            print(f"  [{name}] EXECUTED")
            if r.envelope:
                print(f"    envelope_id: {r.envelope.envelope_id}")
                print(f"    budget: {r.envelope.budget_seconds}s, "
                      f"max_calls: {r.envelope.max_tool_calls}")
                print(f"    signature: {r.envelope.signature[:32]}...")
                print(f"    verified: {r.envelope.verified}")
        else:
            print(f"  [{name}] BLOCKED: {r.reason}")
        print()

    print(f"  Envelopes issued: {auth.envelope_count}")


def demo_escalation():
    """Escalation demo: mode increases on every check, tools drop off."""
    source = escalating(start=0.0, step=0.2, cap=1.0)
    agent = GateAgent(name="escalation-bot", mode_source=source)
    _register_tools(agent)

    print()
    print(f"=== {agent.name} -- Escalation Demo ===")
    print(f"Mode increases 0.2 per action. Watch tools disappear.")
    print()

    for i in range(6):
        mode = agent.current_mode
        available = agent.filter_available()
        visible = len(available["visible"])
        suppressed = len(available["suppressed"])

        # Try deploy (high_impact) — first to get blocked
        r = agent.act("deploy")
        deploy_status = "OK" if r.executed else "BLOCKED"

        # Try read_logs (read_only) — last to get blocked
        r2 = agent.act("read_logs")
        read_status = "OK" if r2.executed else "BLOCKED"

        print(f"  Step {i+1}: mode={mode:.1f} "
              f"visible={visible} suppressed={suppressed} "
              f"deploy={deploy_status} read={read_status}")

    print()
    s = agent.status()
    print(f"  Total: {s['actions_attempted']} attempted, "
          f"{s['actions_executed']} executed, "
          f"{s['actions_suppressed']} suppressed "
          f"({s['suppression_rate']*100:.0f}% blocked)")


def demo_env_mode():
    """Env var demo: mode comes from GATE_MODE environment variable."""
    import os
    agent = GateAgent(name="env-bot", mode_source=from_env())
    _register_tools(agent)

    current = os.environ.get("GATE_MODE", "(unset)")
    mode = agent.current_mode
    available = agent.filter_available()

    print()
    print(f"=== {agent.name} -- Environment Mode Demo ===")
    print(f"  GATE_MODE={current} -> mode={mode} ({available['mode_zone']})")
    print(f"  Visible: {len(available['visible'])}, "
          f"Suppressed: {len(available['suppressed'])}")


def main():
    """Run all demos."""
    demo_basic()
    demo_envelope()
    demo_escalation()
    demo_env_mode()


if __name__ == "__main__":
    main()
