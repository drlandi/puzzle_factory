"""The reviewer benchmark's own tests are tested: every bugged case really fails the hidden tests,
every clean case really passes them, and scoring and cost caps behave."""

from pathlib import Path

import pytest

from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.providers import MockProvider
from factory.router import Router
from m0.review import (
    CASES,
    Case,
    build_review_prompt,
    case_source,
    main,
    make_diff,
    names_the_bug,
    parse_verdict,
)
from m0.run import ROOT, TASKS, run_pytest


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_bugged_cases_fail_and_clean_cases_pass_the_hidden_tests(case: Case) -> None:
    ok, _passed, failed, output = run_pytest(TASKS[case.task], case_source(case), "test_hidden.py")
    if case.is_clean:
        assert ok and failed == 0, output[-500:]
    else:
        assert not ok and failed > 0, f"{case.name} is not a real bug:\n{output[-500:]}"


def test_there_are_six_bugs_and_two_clean_cases() -> None:
    assert sum(not c.is_clean for c in CASES) == 6
    assert sum(c.is_clean for c in CASES) == 2
    assert len({c.name for c in CASES}) == 8


def test_prompt_has_statement_given_files_and_diff_but_no_tests() -> None:
    prompt = build_review_prompt(CASES[0])
    assert "apply_move" in prompt and "class State" in prompt and "+++ b/moves.py" in prompt
    assert "test_hidden" not in prompt and "def test_" not in prompt


def test_diff_adds_a_new_file() -> None:
    diff = make_diff("x.py", "a = 1\nb = 2\n")
    assert diff.startswith("--- /dev/null\n+++ b/x.py\n")
    assert "+a = 1\n" in diff and "+b = 2\n" in diff


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("REQUEST CHANGES\n- bug", "REQUEST CHANGES"),
        ("APPROVE\nLooks fine", "APPROVE"),
        ("Verdict: approve. I would not request changes.", "APPROVE"),
        ("**REQUEST CHANGES** (cannot approve)", "REQUEST CHANGES"),
        ("I am not sure.", "UNCLEAR"),
    ],
)
def test_parse_verdict(reply: str, expected: str) -> None:
    assert parse_verdict(reply) == expected


def test_names_the_bug_needs_a_whole_word() -> None:
    assert names_the_bug("the function apply_move lets a box move", ("apply_move",))
    assert not names_the_bug("the function apply_moves", ("apply_move",))
    assert not names_the_bug("something is wrong", ("apply_move",))


def _router(tmp_path: Path, reply: str) -> tuple[Router, MockProvider]:
    config = load_config(ROOT / "config" / "m0.toml")
    mock = MockProvider(reply)
    router = Router(config, load_prices(ROOT / "config" / "prices.toml"), CostLog(tmp_path / "costs.csv"),
                    {"deepseek": mock, "anthropic": mock, "gemini": mock})  # fmt: skip
    return router, mock


def _run(tmp_path: Path, reply: str, extra: list[str] | None = None) -> tuple[int, str]:
    router, _ = _router(tmp_path, reply)
    code = main(
        ["--role", "reviewer_haiku", "--cost-log", str(tmp_path / "costs.csv"),
         "--results", str(tmp_path / "r.csv"), "--summary", str(tmp_path / "s.md"), *(extra or [])],
        router_factory=lambda: router,
    )  # fmt: skip
    return code, (tmp_path / "s.md").read_text(encoding="utf-8")


def test_a_reviewer_that_always_approves_fails(tmp_path: Path) -> None:
    code, summary = _run(tmp_path, "APPROVE\nLooks good.")
    assert code == 0
    assert "| 0/6 | 0/6 | 0/2 |" in summary and "**FAIL**" in summary


def test_a_reviewer_that_always_flags_without_locating_fails(tmp_path: Path) -> None:
    code, summary = _run(tmp_path, "REQUEST CHANGES\nSomething is off.")
    assert code == 0
    assert "| 6/6 | 0/6 | 2/2 |" in summary and "**FAIL**" in summary


def test_a_reviewer_that_names_every_location_but_flags_clean_code_fails_on_false_alarms(
    tmp_path: Path,
) -> None:
    words = "apply_move move solve dead_squares parse_level is_won"
    code, summary = _run(tmp_path, f"REQUEST CHANGES\nProblems in {words}.")
    assert code == 0
    assert "| 6/6 | 6/6 | 2/2 |" in summary and "**FAIL**" in summary


def test_results_rows_and_cost_refs_are_logged(tmp_path: Path) -> None:
    _run(tmp_path, "APPROVE")
    rows = (tmp_path / "r.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 1 + 8
    refs = (tmp_path / "costs.csv").read_text(encoding="utf-8")
    assert "m0-review-reviewer_haiku-bug_push_into_box-r1" in refs


def test_the_benchmark_cap_stops_the_run(tmp_path: Path) -> None:
    router, _ = _router(tmp_path, "APPROVE")
    code = main(
        ["--role", "reviewer_haiku", "--cost-log", str(tmp_path / "costs.csv"),
         "--results", str(tmp_path / "r.csv"), "--max-usd", "0.000001"],
        router_factory=lambda: router,
    )  # fmt: skip
    assert code == 3
    assert len((tmp_path / "r.csv").read_text(encoding="utf-8").strip().splitlines()) == 1 + 1
