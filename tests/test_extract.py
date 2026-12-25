import pytest

from tdd_agent.llm.extract import extract_code, extract_json


def test_prefers_tagged_python_block():
    text = "Plan:\n```text\nnot code\n```\n```python\ndef f():\n    return 1\n```"
    assert extract_code(text) == "def f():\n    return 1\n"


def test_picks_the_longest_parsing_block():
    small = "print(f(1))"
    big = "def f(x):\n    return x * 2\n"
    text = f"```python\n{big}```\nUsage:\n```python\n{small}\n```"
    assert extract_code(text) == big


def test_untagged_block_and_bare_code():
    assert extract_code("```\nx = 1\n```") == "x = 1\n"
    assert extract_code("def g():\n    pass") == "def g():\n    pass\n"


def test_unclosed_fence_still_works():
    assert extract_code("```python\ndef h():\n    return 2\n") == "def h():\n    return 2\n"


@pytest.mark.parametrize(
    "text", ["", "   ", "Sorry, I cannot help with that.", "```python\ndef broken(:\n```", "'just a string'"]
)
def test_returns_none_without_usable_code(text):
    assert extract_code(text) is None


def test_extract_json_handles_fences_prose_and_braces_in_strings():
    assert extract_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Plan follows {"text": "use {x} here", "n": [1, 2]} thanks') == {
        "text": "use {x} here",
        "n": [1, 2],
    }
    assert extract_json('{"q": "say \\"hi\\""}') == {"q": 'say "hi"'}


@pytest.mark.parametrize("text", ["", "no json", "{not: json}", "[1, 2]"])
def test_extract_json_none(text):
    assert extract_json(text) is None


def test_extract_json_skips_broken_object_and_finds_next():
    assert extract_json('{broken} then {"ok": true}') == {"ok": True}
