"""The HTTP backends are tested against small fake servers, so no model or key is needed."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tdd_agent.llm import AnthropicBackend, BackendError, CallContext, Message, MockBackend, OllamaBackend, make_backend
from tdd_agent.llm.mock import STUB

CTX = CallContext("code", task_id="t")
MSGS = [Message("system", "be careful"), Message("user", "write code")]


class FakeServer:
    def __init__(self, routes):
        self.routes = routes
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, status, body):
                data = json.dumps(body).encode() if not isinstance(body, bytes) else body
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):  # noqa: N802
                outer.requests.append(("GET", self.path, None, dict(self.headers)))
                status, body = outer.routes.get(("GET", self.path), (404, {"error": "nope"}))
                self._reply(status, body)

            def do_POST(self):  # noqa: N802
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(("POST", self.path, payload, {k.lower(): v for k, v in self.headers.items()}))
                status, body = outer.routes.get(("POST", self.path), (404, {"error": "nope"}))
                self._reply(status, body(payload) if callable(body) else body)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def server():
    servers = []

    def make(routes):
        s = FakeServer(routes)
        servers.append(s)
        return s

    yield make
    for s in servers:
        s.close()


def test_ollama_chat_request_and_token_counts(server):
    reply = {
        "model": "qwen2.5-coder:7b",
        "message": {"role": "assistant", "content": "```python\nx = 1\n```"},
        "prompt_eval_count": 321,
        "eval_count": 54,
    }
    srv = server({("POST", "/api/chat"): (200, reply)})
    backend = OllamaBackend(model="qwen2.5-coder:7b", base_url=srv.url, seed=7, temperature=0.2)
    resp = backend.complete(MSGS, CTX, json_mode=True)
    assert (resp.text, resp.prompt_tokens, resp.completion_tokens) == ("```python\nx = 1\n```", 321, 54)
    assert not resp.tokens_estimated and resp.total_tokens == 375
    _, path, payload, _ = srv.requests[0]
    assert path == "/api/chat" and payload["stream"] is False and payload["format"] == "json"
    assert payload["options"] == {"temperature": 0.2, "num_ctx": 8192, "seed": 7}
    assert payload["messages"][0] == {"role": "system", "content": "be careful"}


def test_ollama_errors(server):
    srv = server({("POST", "/api/chat"): (200, {"error": "model 'x' not found"})})
    with pytest.raises(BackendError, match="not found"):
        OllamaBackend(model="x", base_url=srv.url).complete(MSGS, CTX)
    srv2 = server({("POST", "/api/chat"): (200, {"done": True})})
    with pytest.raises(BackendError, match="no message"):
        OllamaBackend(base_url=srv2.url).complete(MSGS, CTX)
    srv3 = server({("POST", "/api/chat"): (500, {"error": "boom"})})
    with pytest.raises(BackendError, match="HTTP 500"):
        OllamaBackend(base_url=srv3.url).complete(MSGS, CTX)
    srv4 = server({("POST", "/api/chat"): (200, b"not json")})
    with pytest.raises(BackendError, match="invalid JSON"):
        OllamaBackend(base_url=srv4.url).complete(MSGS, CTX)
    with pytest.raises(BackendError, match="cannot reach"):
        OllamaBackend(base_url="http://127.0.0.1:9", timeout_s=2).complete(MSGS, CTX)


def test_ollama_describe_records_model_details(server):
    srv = server(
        {
            ("GET", "/api/version"): (200, {"version": "0.9.1"}),
            ("GET", "/api/tags"): (
                200,
                {
                    "models": [
                        {
                            "name": "qwen2.5-coder:7b",
                            "digest": "abcdef1234567890",
                            "details": {"parameter_size": "7.6B", "quantization_level": "Q4_K_M"},
                        }
                    ]
                },
            ),
        }
    )
    info = OllamaBackend(base_url=srv.url).describe()
    assert info["ollama_version"] == "0.9.1" and info["digest"] == "abcdef123456"
    assert info["parameter_size"] == "7.6B" and info["quantization"] == "Q4_K_M"
    assert OllamaBackend(base_url="http://127.0.0.1:9").describe()["ollama_version"] == "unreachable"


def test_ollama_host_env_without_scheme(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "192.168.1.5:11434")
    assert OllamaBackend().base_url == "http://192.168.1.5:11434"


def test_anthropic_request_shape_and_usage(server, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    reply = {
        "type": "message",
        "model": "claude-test",
        "content": [{"type": "text", "text": "hello"}],
        "usage": {"input_tokens": 12, "output_tokens": 3},
    }
    srv = server({("POST", "/v1/messages"): (200, reply)})
    backend = AnthropicBackend(model="claude-test", api_url=srv.url + "/v1/messages")
    resp = backend.complete(MSGS, CTX, json_mode=True)
    assert (resp.text, resp.prompt_tokens, resp.completion_tokens) == ("hello", 12, 3)
    _, _, payload, headers = srv.requests[0]
    assert payload["system"].startswith("be careful") and "JSON" in payload["system"]
    assert payload["messages"] == [{"role": "user", "content": "write code"}]
    assert headers["x-api-key"] == "test-key-not-real" and headers["anthropic-version"]


def test_anthropic_needs_model_and_key(server, monkeypatch):
    with pytest.raises(BackendError, match="--model"):
        AnthropicBackend(model="")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(BackendError, match="ANTHROPIC_API_KEY"):
        AnthropicBackend(model="m").complete(MSGS, CTX)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    srv = server({("POST", "/v1/messages"): (200, {"type": "error", "error": {"message": "overloaded"}})})
    with pytest.raises(BackendError, match="overloaded"):
        AnthropicBackend(model="m", api_url=srv.url + "/v1/messages").complete(MSGS, CTX)


def test_mock_backend_scripts(mini_benchmark, spec):
    mock = MockBackend(script_dir=mini_benchmark / "mock")
    first = mock.complete(MSGS, CallContext("code", "clamp", 0)).text
    later = mock.complete(MSGS, CallContext("code", "clamp", 7)).text
    assert "raise ValueError" not in first and "raise ValueError" in later
    plan = json.loads(mock.complete(MSGS, CallContext("plan", "clamp", extra={"spec": spec})).text)
    assert plan["functions"] == ["clamp"] and len(plan["edge_cases"]) == 4
    assert mock.complete(MSGS, CallContext("tests", "clamp")).text == "No extra tests."
    assert STUB in mock.complete(MSGS, CallContext("code", "unknown")).text
    assert mock.complete(MSGS, CTX).tokens_estimated


def test_make_backend():
    assert make_backend("mock").name == "mock"
    assert make_backend("ollama").model == "qwen2.5-coder:7b"
    assert make_backend("anthropic", model="m").model == "m"
    with pytest.raises(ValueError):
        make_backend("gpt")
