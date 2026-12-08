from pathlib import Path

import pytest

from factory.validate_plan import (
    Check,
    Mutant,
    Plan,
    ValidationResult,
    apply_mutant,
    file_problems,
    format_mutants,
    load_mutants,
    parse_mutants_text,
    spec_problems,
)

ROOT = Path(__file__).resolve().parents[2]
GOOD_SPEC = (ROOT / "games" / "sliding_puzzle" / "GAME_SPEC.md").read_text(encoding="utf-8")


def make_plan(**changes: object) -> Plan:
    base = Plan(
        name="demo_game",
        spec=GOOD_SPEC,
        level_files={"index.txt": "a 1", **{f"l{i}.txt": "x" for i in range(6)}},
        tests={
            "oracle.py": "",
            "test_rules.py": 'import pytest\npytest.importorskip("x")\n',
            "test_solver.py": 'import pytest\npytest.importorskip("x")\nfrom oracle import f\n',
            "test_levels.py": 'import pytest\npytest.importorskip("x")\nfrom oracle import f\n',
            "test_session.py": 'import pytest\npytest.importorskip("x")\n',
        },
        reference={
            n: "" for n in ("__init__.py", "rules.py", "solver.py", "levels.py", "session.py")
        },
        mutants=[],
    )
    for key, value in changes.items():
        setattr(base, key, value)
    return base


def test_a_complete_plan_has_no_problems() -> None:
    plan = make_plan()
    assert spec_problems(plan) == []
    assert file_problems(plan) == []


@pytest.mark.parametrize("name", ["Demo", "demo-game", "a", "1game", "x" * 40, ""])
def test_bad_game_names_are_reported(name: str) -> None:
    assert any("snake_case" in p for p in spec_problems(make_plan(name=name)))


def test_missing_spec_section_is_reported() -> None:
    spec = GOOD_SPEC.replace("## Win condition", "## Something else")
    problems = spec_problems(make_plan(spec=spec))
    assert any("win" in p for p in problems)


def test_out_of_order_spec_sections_are_reported() -> None:
    spec = "\n".join(f"## {name}" for name in ("Moves", "Level format", "State", "Win condition"))
    problems = spec_problems(make_plan(spec=spec))
    assert problems and any("out of order" in p for p in problems)


def test_missing_files_are_reported() -> None:
    plan = make_plan()
    del plan.reference["solver.py"]
    del plan.tests["oracle.py"]
    del plan.level_files["index.txt"]
    text = "\n".join(file_problems(plan))
    assert "solver.py" in text and "oracle.py" in text and "index.txt" in text


def test_too_few_levels_are_reported() -> None:
    plan = make_plan(level_files={"index.txt": "a 1", "a.txt": "x"})
    assert any("fewer than 6" in p for p in file_problems(plan))


def test_tests_without_importorskip_are_reported() -> None:
    plan = make_plan()
    plan.tests["test_rules.py"] = "def test_x():\n    pass\n"
    assert any("importorskip" in p for p in file_problems(plan))


def test_tests_must_use_the_oracle() -> None:
    plan = make_plan()
    plan.tests["test_solver.py"] = 'import pytest\npytest.importorskip("x")\n'
    assert any("oracle" in p for p in file_problems(plan))


def test_apply_mutant_changes_exactly_one_place() -> None:
    assert apply_mutant("a = 1\nb = 2\n", Mutant("f.py", "a = 1", "a = 2")) == "a = 2\nb = 2\n"


@pytest.mark.parametrize(
    "mutant",
    [
        Mutant("f.py", "zzz", "a"),  # not found
        Mutant("f.py", "x", "y"),  # found twice
        Mutant("f.py", "a = 1", "a = 1"),  # no change
    ],
)
def test_invalid_mutants_are_rejected(mutant: Mutant) -> None:
    assert apply_mutant("a = 1\nx x\n", mutant) is None


def test_load_mutants_reads_the_planner_json() -> None:
    mutants = load_mutants('[{"file": "rules.py", "old": "a", "new": "b"}]')
    assert mutants == [Mutant("rules.py", "a", "b")]


@pytest.mark.parametrize("text", ["not json", '[{"file": "x"}]', '{"file": "x"}'])
def test_load_mutants_refuses_bad_input(text: str) -> None:
    with pytest.raises((ValueError, KeyError, TypeError)):
        load_mutants(text)


HARD_CODE = 'if text.startswith("a"):\n    return "x\\n"  # quotes, a backslash and a tab\t'


def test_plain_text_mutants_need_no_escaping() -> None:
    text = (
        f"@@@ MUTANT rules.py\n@@@ OLD\n{HARD_CODE}\n@@@ NEW\nreturn None\n@@@ END\n"
        "@@@ MUTANT solver.py\n@@@ OLD\n    x = 1\n@@@ NEW\n@@@ END\n"
    )
    mutants = parse_mutants_text(text)
    assert mutants == [
        Mutant("rules.py", HARD_CODE, "return None"),
        Mutant("solver.py", "    x = 1", ""),
    ]


def test_format_and_parse_mutants_round_trip() -> None:
    mutants = [Mutant("rules.py", HARD_CODE, "pass"), Mutant("levels.py", "a\nb", "a\nc")]
    assert parse_mutants_text(format_mutants(mutants)) == mutants


@pytest.mark.parametrize(
    "text",
    [
        "",
        "no markers here",
        "@@@ MUTANT rules.py\n@@@ OLD\nx\n@@@ END\n",  # no NEW part
        "@@@ MUTANT a.py\n@@@ OLD\nx\n@@@ NEW\ny\n@@@ END\n@@@ MUTANT b.py\n@@@ OLD\nz\n",  # cut off
    ],
)
def test_plain_text_mutants_refuse_bad_input(text: str) -> None:
    with pytest.raises(ValueError):
        parse_mutants_text(text)


def test_result_markdown_and_failures() -> None:
    result = ValidationResult(
        checks=[Check("one", True), Check("two", False, "line a\nline b | pipe")],
        killed=["k"],
        survivors=["s"],
        rejected=["r"],
    )
    assert not result.passed
    assert result.failures() == "two: line a\nline b | pipe"
    text = result.to_markdown()
    assert "| one | pass |" in text and "**FAIL**" in text
    assert "Survived: s" in text and "Rejected: r" in text
    assert "Mutants killed: 1. Survived: 1. Rejected as invalid: 1." in text
    assert "line b / pipe" in text


def test_unsafe_level_file_names_are_reported() -> None:
    plan = make_plan()
    plan.level_files["../evil.txt"] = "x"
    assert any("bad level file name" in p for p in file_problems(plan))
