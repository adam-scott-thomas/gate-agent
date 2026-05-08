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

__version__ = "0.1.0"
