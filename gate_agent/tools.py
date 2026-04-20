"""Tool registry — maps tool names to callable functions with gate metadata."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class AgentTool:
    """A tool the agent can use, with gate governance metadata."""
    name: str
    execution_class: str
    fn: Callable[..., Any]
    description: str = ""
    inputs: dict[str, str] = field(default_factory=dict)

    def execute(self, **kwargs) -> Any:
        """Run the tool function with the given arguments."""
        return self.fn(**kwargs)


class ToolRegistry:
    """Registry of tools available to the agent."""

    def __init__(self):
        self._tools: dict[str, AgentTool] = {}

    def register(self, name: str, execution_class: str, fn: Callable,
                 description: str = "", inputs: dict[str, str] | None = None):
        """Register a tool with the agent."""
        self._tools[name] = AgentTool(
            name=name,
            execution_class=execution_class,
            fn=fn,
            description=description,
            inputs=inputs or {},
        )

    def get(self, name: str) -> AgentTool | None:
        return self._tools.get(name)

    def all(self) -> list[AgentTool]:
        return list(self._tools.values())

    def to_gate_format(self) -> list[dict[str, Any]]:
        """Export tools in gate-core registration format."""
        return [
            {
                "name": t.name,
                "execution_class": t.execution_class,
                "description": t.description,
                "inputs": t.inputs,
            }
            for t in self._tools.values()
        ]

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools
