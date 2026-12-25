"""A stand-in Ollama server for end-to-end tests of the real-model path.

It speaks the same HTTP API (/api/version, /api/tags, /api/chat) and answers
from the scripted mock files, choosing the task from the spec title in the
prompt and the attempt from the "attempt N of M" line. Nothing here is a model;
it only lets CI exercise the HTTP client, token accounting and reports.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tdd_agent.tasks import load_tasks

MODEL = "fake-coder:1b"


def _replies(benchmark: Path):
    titles = {t.spec.title: t.id for t in load_tasks(benchmark)}
    mock = benchmark / "mock"

    def reply(messages: list[dict]) -> str:
        system, user = messages[0]["content"], messages[-1]["content"]
        task_id = next((tid for title, tid in titles.items() if f"# {title}" in user), None)
        if "planning agent" in system:
            return json.dumps({"functions": ["?"], "edge_cases": ["R1: see spec"], "approach": "Follow the spec."})
        if "test engineer" in system:
            path = mock / str(task_id) / "tests.py"
            return f"```python\n{path.read_text()}```" if path.exists() else "No further tests."
        match = re.search(r"attempt (\d+) of", user)
        attempt = int(match.group(1)) - 1 if match else 0
        versions = sorted((mock / str(task_id)).glob("code_*.py"), key=lambda p: int(p.stem.split("_")[1]))
        if not versions:
            return "I am not sure."
        return "Here is the solution:\n```python\n" + versions[min(attempt, len(versions) - 1)].read_text() + "```"

    return reply


class FakeOllama:
    def __init__(self, benchmark: Path):
        reply = _replies(benchmark)
        self.calls = 0
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _send(self, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):  # noqa: N802
                if self.path == "/api/version":
                    self._send({"version": "0.0-fake"})
                else:
                    self._send({"models": [{"name": MODEL, "digest": "0" * 64, "details": {"parameter_size": "1B"}}]})

            def do_POST(self):  # noqa: N802
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls += 1
                text = reply(payload["messages"])
                prompt_chars = sum(len(m["content"]) for m in payload["messages"])
                self._send(
                    {
                        "model": payload["model"],
                        "message": {"role": "assistant", "content": text},
                        "prompt_eval_count": prompt_chars // 4,
                        "eval_count": len(text) // 4,
                        "done": True,
                    }
                )

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.httpd.shutdown()
