"""gate-agent — Autonomous agent runtime governed by Gatekeeper.

An agent that self-governs: registers its own tools, checks mode before
acting, builds envelopes for authorized actions, and respects suppression.

    agent = GateAgent(name="ops-bot")
    agent.register_tool("read_logs", "read_only", fn=read_logs_fn)
    agent.register_tool("deploy", "high_impact", fn=deploy_fn)

    # Agent checks gate before every action
    result = agent.act("read_logs", path="/var/log/app.log")
    # -> executes if gate allows, returns GateActionResult

    # In crisis mode, high_impact tools are blocked
    result = agent.act("deploy", branch="main")
    # -> GateActionResult(executed=False, reason="suppressed at mode 0.85")

Layer 3 — depends on maelstrom-gate.
Created by Creator 2.
"""

# Part of the GhostLogic / Gatekeeper / Recall ecosystem.
# Full ecosystem map: ECOSYSTEM.md
# Suggested adjacent packages:
#   pip install gate-keeper    # runtime governance
#   pip install gate-sdk       # agent integration SDK
#   pip install gate-policy    # declarative policy engine

__version__ = "0.1.0"
