"""Simple session store: in-memory with optional file persistence."""

import json
from pathlib import Path
from typing import Any


class Session:
    """Single session with message history."""

    def __init__(self, session_key: str, persist_dir: Path | None = None):
        self.session_key = session_key
        self._messages: list[dict[str, Any]] = []
        self._persist_dir = persist_dir
        if persist_dir and persist_dir.exists():
            self._load()

    def get_history(self) -> list[dict[str, Any]]:
        """Return list of {role, content} for LLM (no system)."""
        return [{"role": m["role"], "content": m["content"]} for m in self._messages]

    def add_message(self, role: str, content: str) -> None:
        """Append a message to history."""
        self._messages.append({"role": role, "content": content})

    def save(self) -> None:
        """Persist to file if persist_dir is set."""
        if not self._persist_dir:
            return
        self._persist_dir.mkdir(parents=True, exist_ok=True)
        safe_key = self.session_key.replace("/", "_").replace(":", "_")
        path = self._persist_dir / f"{safe_key}.json"
        path.write_text(json.dumps(self._messages, indent=2), encoding="utf-8")

    def _load(self) -> None:
        """Load messages from file if it exists."""
        safe_key = self.session_key.replace("/", "_").replace(":", "_")
        path = self._persist_dir / f"{safe_key}.json"
        if not path.exists():
            return
        try:
            self._messages = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            self._messages = []


class SessionStore:
    """Get or create sessions; optionally persist under a directory."""

    def __init__(self, persist_dir: Path | None = None):
        self._persist_dir = persist_dir
        self._sessions: dict[str, Session] = {}

    def get_or_create(self, session_key: str) -> Session:
        """Return existing session or create a new one."""
        if session_key not in self._sessions:
            self._sessions[session_key] = Session(session_key, self._persist_dir)
        return self._sessions[session_key]
