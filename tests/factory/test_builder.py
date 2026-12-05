from decimal import Decimal
from pathlib import Path

import pytest

from factory.builder import (
    IssueError,
    build_prompt,
    parse_issue,
    parse_reply,
    report,
    run_build,
)
from factory.cli import EXIT_CHECKS_FAILED, EXIT_ERROR, EXIT_OK, main
from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.providers import ProviderResponse
from factory.router import Router

ROOT = Path(__file__).resolve().parents[2]

ISSUE = """Add the add function

## Files to write
- games/adder.py

## Context files
- docs/notes.md

## Tests that must pass
- tests/test_adder.py
"""

GOOD = "FILE: games/adder.py\n```python\ndef add(a: int, b: int) -> int:\n    return a + b\n```\n"
BAD = "FILE: games/adder.py\n```python\ndef add(a: int, b: int) -> int:\n    return a - b\n```\n"
TEST = (
    "from games.adder import add\n\n\ndef test_add() -> None:\n    assert add(2, 3) == 5\n"
)


class ScriptedProvider:
    """Returns the given replies one after another and remembers the prompts."""

    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.prompts.append(prompt)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return ProviderResponse(reply, 100, 50)


def make_router(tmp_path: Path, provider: ScriptedProvider) -> Router:
    config = load_config(ROOT / "config" / "roles_mock.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    return Router(config, prices, CostLog(tmp_path / "costs.csv"), {"mock": provider})


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "games").mkdir()
    (root / "games" / "__init__.py").write_text("", encoding="utf-8")
    (root / "docs" / "notes.md").write_text("Adding means plus.", encoding="utf-8")
    (root / "tests" / "test_adder.py").write_text(TEST, encoding="utf-8")
    (root / "pyproject.toml").write_text(
        '[tool.mypy]\nstrict = true\nfiles = ["games"]\n', encoding="utf-8"
    )
    return root


def test_parse_issue_reads_the_three_sections() -> None:
    spec = parse_issue(ISSUE)
    assert spec.title == "Add the add function"
    assert spec.write_files == ("games/adder.py",)
    assert spec.context_files == ("docs/notes.md",)
    assert spec.test_files == ("tests/test_adder.py",)


@pytest.mark.parametrize(
    "bad_path",
    [
        ".github/workflows/ci.yml",
        "tests/test_adder.py",
        "engine/base.py",
        "../outside.py",
        "/etc/passwd",
        "games/data.json",
        "factory/router.py",
    ],
)
def test_parse_issue_refuses_unwritable_paths(bad_path: str) -> None:
    text = ISSUE.replace("games/adder.py", bad_path)
    with pytest.raises(IssueError):
        parse_issue(text)


def test_parse_issue_needs_files_and_tests() -> None:
    with pytest.raises(IssueError, match="Files to write"):
        parse_issue("Title\n\n## Tests that must pass\n- tests/test_adder.py\n")
    with pytest.raises(IssueError, match="Tests that must pass"):
        parse_issue("Title\n\n## Files to write\n- games/adder.py\n")


def test_parse_reply_finds_files_and_flags_problems() -> None:
    spec = parse_issue(ISSUE)
    files, problem = parse_reply(GOOD, spec)
    assert problem == "" and "return a + b" in files["games/adder.py"]
    files, problem = parse_reply("no files here", spec)
    assert files == {} and "missing files" in problem
    extra = GOOD + "FILE: tests/test_adder.py\n```python\nassert True\n```\n"
    files, problem = parse_reply(extra, spec)
    assert list(files) == ["games/adder.py"] and "ignored" in problem


def test_prompt_contains_issue_context_and_tests(repo: Path) -> None:
    prompt = build_prompt(parse_issue(ISSUE), repo, None, None)
    assert "Add the add function" in prompt
    assert "Adding means plus." in prompt
    assert "assert add(2, 3) == 5" in prompt


def test_first_attempt_passes_and_writes_the_file(tmp_path: Path, repo: Path) -> None:
    router = make_router(tmp_path, ScriptedProvider(GOOD))
    result = run_build(router, parse_issue(ISSUE), repo, ref="issue-1")
    assert result.passed and len(result.attempts) == 1
    assert result.written == ["games/adder.py"]
    assert "a + b" in (repo / "games" / "adder.py").read_text(encoding="utf-8")
    assert result.cost_usd > Decimal(0)
    rows = (tmp_path / "costs.csv").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 2 and ",issue-1,builder," in rows[1]


def test_failed_attempt_is_retried_with_the_failure_text(tmp_path: Path, repo: Path) -> None:
    provider = ScriptedProvider(BAD, GOOD)
    result = run_build(make_router(tmp_path, provider), parse_issue(ISSUE), repo, ref="issue-1")
    assert result.passed and len(result.attempts) == 2
    assert result.attempts[0].problem.startswith("pytest failed")
    assert "Your previous version of games/adder.py" in provider.prompts[1]
    assert "assert 2 - 3 == 5" in provider.prompts[1] or "pytest failed" in provider.prompts[1]


def test_gives_up_after_three_attempts(tmp_path: Path, repo: Path) -> None:
    provider = ScriptedProvider(BAD)
    result = run_build(make_router(tmp_path, provider), parse_issue(ISSUE), repo, ref="issue-1")
    assert not result.passed and len(result.attempts) == 3 and len(provider.prompts) == 3
    assert "CHECKS STILL FAILING" in report(parse_issue(ISSUE), result, "mock-cheap")


def test_cosmetic_import_order_is_autofixed(tmp_path: Path, repo: Path) -> None:
    messy = (
        "FILE: games/adder.py\n```python\nimport sys\nimport os\n\n\n"
        "def add(a: int, b: int) -> int:\n    return a + b + 0 * len(os.sep + sys.platform)\n```\n"
    )
    result = run_build(make_router(tmp_path, ScriptedProvider(messy)), parse_issue(ISSUE), repo,
                       ref="issue-1")  # fmt: skip
    assert result.passed, result.attempts[0].problem


def test_model_written_code_cannot_see_secrets(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "secret-value")
    (repo / "tests" / "test_adder.py").write_text(
        TEST + "\n\ndef test_no_secret() -> None:\n    import os\n\n"
        "    assert 'GEMINI_API_KEY' not in os.environ\n",
        encoding="utf-8",
    )
    result = run_build(make_router(tmp_path, ScriptedProvider(GOOD)), parse_issue(ISSUE), repo,
                       ref="issue-1")  # fmt: skip
    assert result.passed, result.attempts[0].problem


def run_cli(tmp_path: Path, repo: Path, issue: str, provider: ScriptedProvider) -> int:
    (tmp_path / "issue.md").write_text(issue, encoding="utf-8")
    return main(
        [
            "code",
            "--ref", "issue-1",
            "--input", str(tmp_path / "issue.md"),
            "--output", str(tmp_path / "pr_body.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
            "--repo", str(repo),
        ],
        router=make_router(tmp_path, provider),
    )  # fmt: skip


def test_cli_code_exit_codes(tmp_path: Path, repo: Path) -> None:
    assert run_cli(tmp_path, repo, ISSUE, ScriptedProvider(GOOD)) == EXIT_OK
    assert "ALL CHECKS PASSED" in (tmp_path / "pr_body.md").read_text(encoding="utf-8")
    assert run_cli(tmp_path, repo, ISSUE, ScriptedProvider(BAD)) == EXIT_CHECKS_FAILED
    assert run_cli(tmp_path, repo, "No sections here", ScriptedProvider(GOOD)) == EXIT_ERROR
    assert "Files to write" in (tmp_path / "pr_body.md").read_text(encoding="utf-8")


def test_skipped_tests_do_not_count_as_passing(tmp_path: Path, repo: Path) -> None:
    (repo / "tests" / "test_adder.py").write_text(
        "import pytest\n\npytest.importorskip('games.no_such_module')\n", encoding="utf-8"
    )
    result = run_build(make_router(tmp_path, ScriptedProvider(GOOD)), parse_issue(ISSUE), repo,
                       ref="issue-1", max_attempts=1)  # fmt: skip
    assert not result.passed and "skipped" in result.attempts[0].problem


def test_lint_problem_anywhere_in_the_repo_fails_the_build(tmp_path: Path, repo: Path) -> None:
    (repo / "docs" / "stray.py").write_text("import sys\nimport os\n", encoding="utf-8")
    result = run_build(make_router(tmp_path, ScriptedProvider(GOOD)), parse_issue(ISSUE), repo,
                       ref="issue-1", max_attempts=1)  # fmt: skip
    assert not result.passed and result.attempts[0].problem.startswith("ruff failed")


def test_expected_to_fail_tests_do_not_count_as_passing(tmp_path: Path, repo: Path) -> None:
    (repo / "tests" / "test_adder.py").write_text(
        "import pytest\n\n\n@pytest.mark.xfail\ndef test_not_fixed() -> None:\n    assert False\n\n\n"
        "def test_ok() -> None:\n    assert True\n",
        encoding="utf-8",
    )
    result = run_build(make_router(tmp_path, ScriptedProvider(GOOD)), parse_issue(ISSUE), repo,
                       ref="issue-1", max_attempts=1)  # fmt: skip
    assert not result.passed and "expected-to-fail" in result.attempts[0].problem
