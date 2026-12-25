import pytest

from tdd_agent.spec import SpecError, load_spec, parse_spec
from tdd_agent.tasks import load_tasks

from conftest import SPEC


def test_parses_title_interface_and_requirements(spec):
    assert spec.title == "Clamp"
    assert spec.summary == "Keep a value inside a range."
    assert spec.functions == ("clamp",)
    assert [r.id for r in spec.requirements] == ["R1", "R2", "R3", "R4"]
    assert spec.requirement("r4").text.startswith("`low > high`")


def test_parses_examples_with_values_and_raises(spec):
    first, _, last = spec.examples
    assert first.call == "clamp(5, 0, 10)" and first.expected == "5" and first.raises is None
    assert last.raises == "ValueError" and last.expected is None


def test_interface_imports_are_kept():
    text = SPEC.replace(
        "def clamp(value, low, high) -> int: ...",
        "from datetime import date\n\ndef clamp(value, low, high) -> int: ...",
    )
    assert parse_spec(text).imports == ("from datetime import date",)


def test_wrapped_requirement_lines_are_joined():
    text = SPEC.replace("- **R1** Values below `low` return `low`.", "- **R1** Values below `low`\n  return `low`.")
    assert parse_spec(text).requirement("R1").text == "Values below `low` return `low`."


def test_headings_inside_code_blocks_are_not_sections():
    text = SPEC.replace(
        "def clamp(value, low, high) -> int: ...", "# not a title\ndef clamp(value, low, high) -> int: ..."
    )
    assert parse_spec(text).title == "Clamp"


@pytest.mark.parametrize(
    "mutation,message",
    [
        (lambda s: s.replace("# Clamp\n", ""), "Title"),
        (lambda s: s.replace("## Interface", "## Signature"), "Interface"),
        (lambda s: s.replace("## Requirements", "## Notes"), "Requirements"),
        (lambda s: s.replace("- **R2**", "- **R1**"), "duplicate"),
        (lambda s: s.replace("- **R", "- R"), "no requirements"),
        (lambda s: s.replace("`clamp(5, 0, 10)`", "`print(5)`"), "declared function"),
        (lambda s: s.replace("`clamp(5, 0, 10)`", "`clamp(5,`"), "not valid Python"),
        (lambda s: s.replace("def clamp(value, low, high) -> int: ...", "x = 1"), "declares no function"),
        (lambda s: s.replace("def clamp(value, low, high) -> int: ...", "def clamp(:"), "not valid Python"),
    ],
)
def test_format_errors_are_reported(mutation, message):
    with pytest.raises(SpecError, match=message):
        parse_spec(mutation(SPEC))


def test_missing_code_block_is_an_error():
    text = SPEC.replace("```python\ndef clamp(value, low, high) -> int: ...\n```", "def clamp(value, low, high)")
    with pytest.raises(SpecError, match="code block"):
        parse_spec(text)


def test_examples_section_is_optional():
    text = SPEC.split("## Examples")[0]
    assert parse_spec(text).examples == ()


def test_every_benchmark_spec_parses():
    tasks = load_tasks()
    assert len(tasks) == 15
    for task in tasks:
        assert task.spec.requirements and task.spec.examples, task.id
        assert load_spec(task.spec_path).title == task.spec.title
