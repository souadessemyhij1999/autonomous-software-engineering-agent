from .anthropic import AnthropicBackend
from .base import Backend, BackendError, CallContext, LLMResponse, Message
from .extract import extract_code, extract_json
from .mock import MockBackend
from .ollama import OllamaBackend


def make_backend(
    name: str, model: str = "", temperature: float = 0.0, seed: int | None = None, base_url: str | None = None
) -> Backend:
    if name == "mock":
        return MockBackend(temperature=temperature, seed=seed)
    if name == "ollama":
        return OllamaBackend(model=model or "qwen2.5-coder:7b", base_url=base_url, temperature=temperature, seed=seed)
    if name == "anthropic":
        return AnthropicBackend(model=model, temperature=temperature, seed=seed)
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
