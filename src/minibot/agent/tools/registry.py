"""Tool registry: register tools and execute by name."""

from typing import Any


class ToolRegistry:
    """Register tools and provide definitions + execution."""

    def __init__(self):
        self._tools: dict[str, dict[str, Any]] = {}  # name -> {definition, execute_fn}

    def register(
        self,
        name: str,
        description: str,
        properties: dict[str, Any],
        required: list[str],
        execute_fn: callable,
    ) -> None:
        """Register a tool with OpenAI-style definition and async execute function."""
        self._tools[name] = {
            "definition": {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": {"type": "object", "properties": properties, "required": required},
                },
            },
            "execute": execute_fn,
        }

    def get_definitions(self) -> list[dict[str, Any]]:
        """Return list of tool definitions for the LLM."""
        return [t["definition"] for t in self._tools.values()]

    def has_tool(self, name: str) -> bool:
        """Return True if a tool with this name is registered."""
        return name in self._tools

    async def execute(self, name: str, arguments: dict[str, Any]) -> str:
        """Execute a tool by name; return result string or error message."""
        if name not in self._tools:
            return f"Error: unknown tool '{name}'"
        try:
            fn = self._tools[name]["execute"]
            result = await fn(**arguments)
            return result if isinstance(result, str) else str(result)
        except Exception as e:
            return f"Error: {e}"
