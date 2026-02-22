"""LiteLLM-based provider for OpenRouter, OpenAI, and Minimax."""

import json
import os
from dataclasses import dataclass
from typing import Any

import litellm


@dataclass
class ToolCallRequest:
    """A tool call from the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    """Response from the LLM."""

    content: str | None
    tool_calls: list[ToolCallRequest] = ()
    finish_reason: str = "stop"

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


class LiteLLMProvider:
    """Single provider implementation using LiteLLM (openrouter, openai, minimax)."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        api_base: str | None = None,
        model: str = "anthropic/claude-3.5-sonnet",
    ):
        self.provider = provider
        self.api_key = api_key
        self.api_base = api_base
        self.model = model

    def get_default_model(self) -> str:
        return self.model

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> LLMResponse:
        """Send chat completion; support openrouter, openai, minimax."""
        model = model or self.model
        # LiteLLM routes by model prefix: use openrouter/... for OpenRouter
        if self.provider == "openrouter" and not model.startswith("openrouter/"):
            model = f"openrouter/{model}"
        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            kwargs["tools"] = tools

        # Set env so LiteLLM uses our key and base
        if self.provider == "openrouter":
            os.environ["OPENROUTER_API_KEY"] = self.api_key or ""
            if self.api_base:
                os.environ["OPENROUTER_API_BASE"] = self.api_base
        elif self.provider == "openai":
            os.environ["OPENAI_API_KEY"] = self.api_key or ""
            if self.api_base:
                os.environ["OPENAI_API_BASE"] = self.api_base
        elif self.provider == "minimax":
            os.environ["MINIMAX_API_KEY"] = self.api_key or ""
            if self.api_base:
                os.environ["MINIMAX_API_BASE"] = self.api_base

        # LiteLLM also accepts api_key in the call
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base

        response = await litellm.acompletion(**kwargs)
        choice = response.choices[0] if response.choices else None
        if not choice:
            return LLMResponse(content="", finish_reason="stop")

        message = choice.message
        content = getattr(message, "content", None) or ""
        finish_reason = getattr(choice, "finish_reason", "stop") or "stop"

        tool_calls: list[ToolCallRequest] = []
        raw_tool_calls = getattr(message, "tool_calls", None) or []
        for tc in raw_tool_calls:
            tid = getattr(tc, "id", "") or ""
            f = getattr(tc, "function", None)
            name = getattr(f, "name", "") or "" if f else ""
            args_str = getattr(f, "arguments", "") or "" if f else "{}"
            try:
                arguments = json.loads(args_str) if isinstance(args_str, str) else (args_str or {})
            except json.JSONDecodeError:
                arguments = {}
            tool_calls.append(ToolCallRequest(id=tid, name=name, arguments=arguments))

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
        )
