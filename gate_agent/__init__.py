"""gate-agent — Autonomous agent runtime governed by Maelstrom Gate.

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

Layer 3 — depends on gate-core, gate-sdk, gate-server.
Created by Creator 2.
"""

__version__ = "0.1.0"
