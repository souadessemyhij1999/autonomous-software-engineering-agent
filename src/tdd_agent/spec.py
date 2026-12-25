"""Parse the Markdown task format into something the agents can work with.

A spec has a title, an ``## Interface`` section with a Python code block of
signatures, ``## Requirements`` written as ``- **R1** text`` and an optional
``## Examples`` table of ``| `call` | result |`` rows. Everything else is kept as
free text so a human can still read the file as ordinary Markdown.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path


class SpecError(ValueError):
    """The Markdown does not follow the task format."""


@dataclass(frozen=True)
class Requirement:
    id: str
    text: str


@dataclass(frozen=True)
class Example:
    call: str
    expected: str | None = None  # Python literal source, e.g. '"normal"'
    raises: str | None = None  # exception name, e.g. 'TypeError'


@dataclass(frozen=True)
class Spec:
    title: str
    summary: str
    interface: str
    functions: tuple[str, ...]
    imports: tuple[str, ...]
    requirements: tuple[Requirement, ...]
    examples: tuple[Example, ...] = ()
    raw: str = field(default="", repr=False)

    def requirement(self, req_id: str) -> Requirement | None:
        for req in self.requirements:
            if req.id.lower() == req_id.lower():
                return req
        return None


_REQ = re.compile(r"^\s*[-*]\s+\*\*(R\d+)\*\*\s*(.+)$")
_ROW = re.compile(r"^\|\s*`(?P<call>.+?)`\s*\|\s*(?P<result>.+?)\s*\|\s*$")
_RAISES = re.compile(r"^raises\s+`?(?P<exc>[A-Za-z_][A-Za-z0-9_]*)`?$")
_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)


def _sections(text: str) -> tuple[str, str, dict[str, str]]:
    title = ""
    preamble: list[str] = []
    sections: dict[str, list[str]] = {}
    current: list[str] | None = None
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if not in_fence and line.startswith("## "):
            current = sections.setdefault(line[3:].strip().lower(), [])
            continue
        (preamble if current is None else current).append(line)
    return title, "\n".join(preamble).strip(), {k: "\n".join(v).strip() for k, v in sections.items()}


def _interface(body: str) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    match = _FENCE.search(body)
    if not match:
        raise SpecError("the Interface section needs a ```python code block")
    code = match.group(1).strip()
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise SpecError(f"the Interface block is not valid Python: {exc.msg}") from exc
    names = tuple(
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    )
    imports = tuple(
        ast.get_source_segment(code, n) or "" for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
    )
    if not names:
        raise SpecError("the Interface block declares no function or class")
    return code, names, imports


def _requirements(body: str) -> tuple[Requirement, ...]:
    reqs: list[Requirement] = []
    for line in body.splitlines():
        match = _REQ.match(line)
        if match:
            reqs.append(Requirement(match.group(1), match.group(2).strip()))
        elif reqs and line.startswith("  ") and line.strip():
            last = reqs.pop()  # wrapped continuation line
            reqs.append(Requirement(last.id, f"{last.text} {line.strip()}"))
    if not reqs:
        raise SpecError("no requirements found; write them as '- **R1** text'")
    ids = [r.id for r in reqs]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise SpecError(f"duplicate requirement ids: {', '.join(duplicates)}")
    return tuple(reqs)


def _examples(body: str, functions: tuple[str, ...]) -> tuple[Example, ...]:
    examples: list[Example] = []
    for line in body.splitlines():
        match = _ROW.match(line.strip())
        if not match:
            continue
        call, result = match.group("call"), match.group("result").strip()
        try:
            node = ast.parse(call, mode="eval").body
        except SyntaxError as exc:
            raise SpecError(f"example call is not valid Python: {call}") from exc
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in functions):
            raise SpecError(f"example must call a declared function: {call}")
        raises = _RAISES.match(result)
        if raises:
            examples.append(Example(call=call, raises=raises.group("exc")))
            continue
        literal = result.strip("`").strip()
        examples.append(Example(call=call, expected=literal))
    return tuple(examples)


def parse_spec(text: str) -> Spec:
    title, summary, sections = _sections(text)
    if not title:
        raise SpecError("missing '# Title' line")
    if "interface" not in sections:
        raise SpecError("missing '## Interface' section")
    if "requirements" not in sections:
        raise SpecError("missing '## Requirements' section")
    code, functions, imports = _interface(sections["interface"])
    return Spec(
        title=title,
        summary=summary,
        interface=code,
        functions=functions,
        imports=imports,
        requirements=_requirements(sections["requirements"]),
        examples=_examples(sections.get("examples", ""), functions),
        raw=text,
    )


def load_spec(path: str | Path) -> Spec:
    return parse_spec(Path(path).read_text(encoding="utf-8"))
