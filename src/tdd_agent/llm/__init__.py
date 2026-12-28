from .anthropic import AnthropicBackend
from .base import Backend, BackendError, CallContext, LLMResponse, Message
from .extract import extract_code, extract_json
from .mock import MockBackend
from .ollama import OllamaBackend


def make_backend(
    name: str,
    model: str = "",
    temperature: float = 0.0,
    seed: int | None = None,
    base_url: str | None = None,
    timeout_s: float = 900.0,
) -> Backend:
    """``timeout_s`` is per model reply; a laptop CPU can need several minutes for a long one."""
    common = {"temperature": temperature, "seed": seed, "timeout_s": timeout_s}
    if name == "mock":
        return MockBackend(**common)
    if name == "ollama":
        return OllamaBackend(model=model or "qwen2.5-coder:7b", base_url=base_url, **common)
    if name == "anthropic":
        return AnthropicBackend(model=model, **common)
    raise ValueError(f"unknown backend: {name} (choose mock, ollama or anthropic)")


__all__ = [
    "AnthropicBackend",
    "Backend",
    "BackendError",
    "CallContext",
    "LLMResponse",
    "Message",
    "MockBackend",
    "OllamaBackend",
    "extract_code",
    "extract_json",
    "make_backend",
]
