"""Context builder: system prompt and message list for the LLM."""

import platform
from datetime import datetime
from pathlib import Path
from typing import Any


class ContextBuilder:
    """Builds system prompt and message list from workspace files and history."""

    BOOTSTRAP_FILES = ["AGENTS.md", "SOUL.md", "USER.md"]

    def __init__(self, workspace: Path):
        self.workspace = workspace

    def build_system_prompt(self, include_heartbeat: bool = False) -> str:
        """Build system prompt from identity + bootstrap files + optional memory + optional HEARTBEAT.md."""
        parts = []
        parts.append(self._get_identity())
        bootstrap = self._load_bootstrap_files()
        if bootstrap:
            parts.append(bootstrap)
        memory = self._load_memory()
        if memory:
            parts.append(f"# Memory\n\n{memory}")
        if include_heartbeat:
            heartbeat = self._load_heartbeat()
            if heartbeat:
                parts.append(f"# Heartbeat checklist (HEARTBEAT.md)\n\n{heartbeat}")
        return "\n\n---\n\n".join(parts)

    def _get_identity(self) -> str:
        """Core identity and runtime info."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
        workspace_path = str(self.workspace.expanduser().resolve())
        system = platform.system()
        runtime = f"{'macOS' if system == 'Darwin' else system} {platform.machine()}, Python {platform.python_version()}"
        return f"""# minibot

You are a helpful AI assistant. Be concise, accurate, and friendly.

## Current Time
{now}

## Runtime
{runtime}

## Workspace
Your workspace is at: {workspace_path}
- Memory: {workspace_path}/memory/MEMORY.md

When remembering something important, you can ask the user to note it or (if you have a write tool) write to the memory file."""

    def _load_bootstrap_files(self) -> str:
        """Load AGENTS.md, SOUL.md, USER.md from workspace."""
        parts = []
        for filename in self.BOOTSTRAP_FILES:
            path = self.workspace / filename
            if path.exists():
                parts.append(f"## {filename}\n\n{path.read_text(encoding='utf-8')}")
        return "\n\n".join(parts) if parts else ""

    def _load_memory(self) -> str:
        """Load memory/MEMORY.md if present."""
        path = self.workspace / "memory" / "MEMORY.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    def _load_heartbeat(self) -> str:
        """Load HEARTBEAT.md if present (for heartbeat runs)."""
        path = self.workspace / "HEARTBEAT.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    def build_messages(
        self,
        history: list[dict[str, Any]],
        current_message: str,
        include_heartbeat: bool = False,
    ) -> list[dict[str, Any]]:
        """Build full message list: system + history + current user message."""
        messages = []
        system_prompt = self.build_system_prompt(include_heartbeat=include_heartbeat)
        messages.append({"role": "system", "content": system_prompt})
        messages.extend(history)
        messages.append({"role": "user", "content": current_message})
        return messages

    def add_assistant_message(
        self,
        messages: list[dict[str, Any]],
        content: str | None,
        tool_calls: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Append assistant message (optionally with tool_calls)."""
        msg: dict[str, Any] = {"role": "assistant", "content": content or ""}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        messages.append(msg)
        return messages

    def add_tool_result(
        self,
        messages: list[dict[str, Any]],
        tool_call_id: str,
        tool_name: str,
        result: str,
    ) -> list[dict[str, Any]]:
        """Append tool result message."""
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "name": tool_name,
            "content": result,
        })
        return messages
