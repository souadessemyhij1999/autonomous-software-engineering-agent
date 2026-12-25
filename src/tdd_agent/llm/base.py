"""The small interface every model backend implements."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class BackendError(RuntimeError):
    """The model could not be reached or returned something unusable."""


@dataclass(frozen=True)
class Message:
    role: str  # system | user | assistant
    content: str


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0
    model: str = ""
    tokens_estimated: bool = False

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class CallContext:
    """Who is calling and why. Real models ignore it; the scripted mock uses it to pick a reply."""

    purpose: str  # plan | tests | code
    task_id: str = ""
    attempt: int = 0
    extra: dict = field(default_factory=dict)


class Backend(ABC):
    name = "abstract"

    def __init__(self, model: str = "", temperature: float = 0.0, seed: int | None = None, timeout_s: float = 300.0):
        self.model = model
        self.temperature = temperature
        self.seed = seed
        self.timeout_s = timeout_s

    @abstractmethod
    def complete(self, messages: list[Message], ctx: CallContext, *, json_mode: bool = False) -> LLMResponse: ...

    def describe(self) -> dict:
        """Metadata recorded with every benchmark run."""
        return {"backend": self.name, "model": self.model, "temperature": self.temperature, "seed": self.seed}


def post_json(
    url: str, payload: dict, headers: dict[str, str] | None = None, timeout: float = 300.0
) -> tuple[dict, float]:
    """POST JSON with the standard library only, returning (body, seconds)."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - URL is user configured
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise BackendError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise BackendError(f"cannot reach {url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise BackendError(f"invalid JSON from {url}") from exc
    return body, time.monotonic() - start


def get_json(url: str, timeout: float = 10.0) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as exc:
        raise BackendError(f"cannot reach {url}: {exc}") from exc
