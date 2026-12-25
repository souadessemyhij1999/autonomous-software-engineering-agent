"""Claude through the Messages API. The key is read from ANTHROPIC_API_KEY and never logged."""

from __future__ import annotations

import os

from .base import Backend, BackendError, CallContext, LLMResponse, Message, post_json

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


class AnthropicBackend(Backend):
    name = "anthropic"

    def __init__(self, model: str, max_tokens: int = 4096, api_url: str = API_URL, **kwargs):
        if not model:
            raise BackendError("pass --model for the anthropic backend, e.g. a current Claude model id")
        super().__init__(model=model, **kwargs)
        self.max_tokens = max_tokens
        self.api_url = api_url

    def _key(self) -> str:
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise BackendError("ANTHROPIC_API_KEY is not set")
        return key

    def complete(self, messages: list[Message], ctx: CallContext, *, json_mode: bool = False) -> LLMResponse:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        chat = [{"role": m.role, "content": m.content} for m in messages if m.role != "system"]
        if json_mode:
            system += "\n\nReply with a single JSON object and nothing else."
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": chat,
        }
        if system:
            payload["system"] = system
        headers = {"x-api-key": self._key(), "anthropic-version": API_VERSION}
        body, seconds = post_json(self.api_url, payload, headers=headers, timeout=self.timeout_s)
        if body.get("type") == "error":
            raise BackendError(f"anthropic: {body.get('error', {}).get('message', 'unknown error')}")
        text = "".join(block.get("text", "") for block in body.get("content", []) if block.get("type") == "text")
        usage = body.get("usage", {})
        return LLMResponse(
            text=text,
            prompt_tokens=int(usage.get("input_tokens") or 0),
            completion_tokens=int(usage.get("output_tokens") or 0),
            latency_s=seconds,
            model=body.get("model", self.model),
        )
