import pytest

from tdd_agent.policy import check_code


@pytest.mark.parametrize(
    "code",
    [
        "import math\nfrom decimal import Decimal, ROUND_HALF_UP\n\ndef f(x):\n    return math.floor(x)\n",
        "from __future__ import annotations\nimport re\nfrom collections import Counter\n",
        "class A:\n    def __init__(self):\n        self.x = 1\n\n    def __repr__(self):\n        return 'A'\n",
        "if __name__ == '__main__':\n    pass\n",
    ],
)
def test_ordinary_solutions_pass(code):
    assert check_code(code) == []


@pytest.mark.parametrize(
    "code,rule",
    [
        ("import os\n", "import"),
        ("import os.path\n", "import"),
        ("from subprocess import run\n", "import"),
        ("import socket, math\n", "import"),
        ("from . import x\n", "import"),
        ("import io\n", "import"),
        ("import pytest\n", "import"),
        ("open('/etc/passwd')\n", "call"),
        ("eval('1+1')\n", "call"),
        ("exec('x=1')\n", "call"),
        ("__import__('os')\n", "call"),
        ("getattr(object, 'x')\n", "call"),
        ("().__class__.__bases__[0].__subclasses__()\n", "dunder"),
        ("f = lambda: 0\nf.__globals__\n", "dunder"),
        ("x = __builtins__\n", "dunder"),
    ],
)
def test_dangerous_code_is_rejected(code, rule):
    violations = check_code(code)
    assert violations and violations[0].rule == rule
    assert str(violations[0]).startswith("line ")


def test_syntax_errors_are_reported_as_such():
    (v,) = check_code("def f(:\n")
    assert v.rule == "syntax" and v.line == 1


def test_tests_may_import_pytest_and_solution_but_not_os():
    assert check_code("import pytest\nfrom solution import f\n", kind="test") == []
    assert check_code("import os\n", kind="test")[0].rule == "import"
    assert check_code("x = 0\ndef test_a():\n    global x\n", kind="test")[0].rule == "scope"


def test_duplicates_are_collapsed():
    assert len(check_code("import os\n")) == 1


def test_unknown_kind_is_an_error():
    with pytest.raises(ValueError):
        check_code("", kind="other")
