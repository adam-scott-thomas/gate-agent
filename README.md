# gate-agent

[![status](https://img.shields.io/badge/status-v0.1.0-blue)]()
[![tests](https://img.shields.io/badge/tests-52_passing-brightgreen)]()
[![license](https://img.shields.io/badge/license-Apache_2.0-green)]()

> Full agent runtime for Maelstrom Gate. Self-dogfooding — the agent governs
> itself.

`gate-pilot` is the minimal reference loop. `gate-agent` is the complete
runtime: tool registry, envelope-signed actions, pluggable mode sources (static,
env, callable, escalating), suppression-aware action history. Every action
passes through the agent's own gate; nothing executes without clearing the
threshold.

## Install

```bash
pip install gate-agent  # once published
# or from source:
pip install -e .[dev]
```

## Quick example

```python
from gate_agent import GateAgent

agent = GateAgent(name="ops-bot")
agent.register_tool("read_logs",   "read_only",       fn=read_logs_fn)
agent.register_tool("suggest_fix", "advisory",        fn=suggest_fn)
agent.register_tool("deploy",      "high_impact",     fn=deploy_fn)

# Normal mode — all tools usable
result = agent.act("read_logs", path="/var/log/app.log")
# ActionResult(executed=True, result="[logs from ...]", mode=0.0, ...)

# Crisis mode — high-impact blocked
agent.set_mode(0.85)
result = agent.act("deploy", branch="main")
# ActionResult(executed=False, reason="suppressed at mode 0.85", ...)
```

## Run the demo

```bash
gate-agent          # escalating-mode demo, 5 tools across all classes
# or: python -m gate_agent
```

## Mode sources

```python
from gate_agent.mode_sources import from_static, from_env, from_callable, escalating

agent = GateAgent(name="bot", mode_source=from_env("THREAT_LEVEL"))
# or a callable that climbs over time:
agent.mode_source = escalating(start=0.0, rate=0.05)
```

## Envelope signing

Every allowed action can issue an HMAC-signed envelope recording *what ran, at
what mode, against what tool spec*. Envelopes are verifiable standalone — they
don't require the agent to still be running.

```python
agent = GateAgent(name="bot", signing_key="hmac-key")
result = agent.act("read_logs")
print(result.envelope.signature)  # HMAC-SHA256
```

## State + suppression

```python
agent.state.actions_attempted    # total tries
agent.state.actions_executed     # actual runs
agent.state.actions_suppressed   # gate-denied
agent.state.suppression_rate     # float
agent.state.history              # list[ActionResult]
```

## Tests

```bash
pytest tests/
```

52 tests across runtime, envelope signing, mode sources, and failure injection.

## How it fits

Layer 3 (runtime) in [Maelstrom Gate](https://github.com/adam-scott-thomas/maelstrom-gate).
Depends on `maelstrom-gate`, `gate-sdk`, `httpx`. Optional `server` extra wires
`gate-server` for remote gate backends.

`gate-agent` is the thing you'd actually embed in a real autonomous system.
`gate-pilot` is the thing you'd read first to understand the pattern.

## License

Apache-2.0.
