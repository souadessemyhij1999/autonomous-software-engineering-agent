"""Local models through Ollama's HTTP API. Free, private, no API key."""

from __future__ import annotations

import os

from .base import Backend, BackendError, CallContext, LLMResponse, Message, get_json, post_json

DEFAULT_URL = "http://127.0.0.1:11434"


class OllamaBackend(Backend):
    name = "ollama"

    def __init__(self, model: str = "qwen2.5-coder:7b", base_url: str | None = None, num_ctx: int = 8192, **kwargs):
        super().__init__(model=model, **kwargs)
        self.base_url = (base_url or os.environ.get("OLLAMA_HOST") or DEFAULT_URL).rstrip("/")
        if not self.base_url.startswith("http"):
            self.base_url = "http://" + self.base_url
        self.num_ctx = num_ctx

    def complete(self, messages: list[Message], ctx: CallContext, *, json_mode: bool = False) -> LLMResponse:
        options: dict = {"temperature": self.temperature, "num_ctx": self.num_ctx}
        if self.seed is not None:
            options["seed"] = self.seed
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": options,
        }
        if json_mode:
            payload["format"] = "json"
        body, seconds = post_json(f"{self.base_url}/api/chat", payload, timeout=self.timeout_s)
        if "error" in body:
            raise BackendError(f"ollama: {body['error']}")
        try:
            text = body["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise BackendError("ollama reply has no message content") from exc
        return LLMResponse(
            text=text,
            prompt_tokens=int(body.get("prompt_eval_count") or 0),
            completion_tokens=int(body.get("eval_count") or 0),
            latency_s=seconds,
            model=body.get("model", self.model),
        )

    def describe(self) -> dict:
        info = super().describe() | {"base_url": self.base_url, "num_ctx": self.num_ctx}
        try:
            info["ollama_version"] = get_json(f"{self.base_url}/api/version").get("version")
            tags = get_json(f"{self.base_url}/api/tags").get("models", [])
            match = next((t for t in tags if t.get("name") == self.model or t.get("model") == self.model), None)
            if match:
                details = match.get("details", {})
                info.update(
                    digest=match.get("digest", "")[:12],
                    parameter_size=details.get("parameter_size"),
                    quantization=details.get("quantization_level"),
                )
        except BackendError:
            info["ollama_version"] = "unreachable"
        return info
