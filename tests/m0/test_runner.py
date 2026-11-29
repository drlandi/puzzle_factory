import csv
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.providers import ProviderResponse
from factory.router import Router
from m0.run import (
    MAX_ATTEMPTS,
    RESULT_HEADER,
    TASKS,
    clean_env,
    count_tests,
    extract_code,
    m0_spent,
    main,
    summary_table,
)

ROOT = Path(__file__).resolve().parents[2]
REF = {
    "t1_parse": "parse.py",
    "t2_move": "moves.py",
    "t3_undo": "undo.py",
    "t4_solver": "solver.py",
    "t5_deadlock": "deadlock.py",
}


def reference(task: str) -> str:
    return (ROOT / "m0" / "reference" / REF[task]).read_text(encoding="utf-8")


def fenced(code: str) -> str:
    return f"Here you go.\n```python\n{code}```\nDone."


class Scripted:
    """Fake provider: answers with the next scripted reply (the last one repeats)."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.calls = 0

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return ProviderResponse(reply, 1000, 200)


def make_factory(provider: Scripted, log: Path, stop: str = "20"):  # type: ignore[no-untyped-def]
    config = load_config(ROOT / "config" / "m0.toml")
    if stop != "20":
        tiny = replace(config.budget, warn_usd=Decimal(stop) / 2, stop_usd=Decimal(stop))
        config = replace(config, budget=tiny)
    prices = load_prices(ROOT / "config" / "prices.toml")
    return lambda: Router(config, prices, CostLog(log), {"deepseek": provider})


def run_main(tmp: Path, provider: Scripted, tasks: str, extra: list[str] | None = None,
             stop: str = "20") -> int:  # fmt: skip
    return main(
        ["--role", "builder_deepseek", "--tasks", tasks, "--runs", "1",
         "--cost-log", str(tmp / "costs.csv"), "--results", str(tmp / "runs.csv"),
         "--summary", str(tmp / "summary.md"), *(extra or [])],
        router_factory=make_factory(provider, tmp / "costs.csv", stop),
    )  # fmt: skip


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_correct_answer_passes_first_attempt(tmp_path: Path) -> None:
    provider = Scripted([fenced(reference("t1_parse"))])
    assert run_main(tmp_path, provider, "t1_parse") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["hidden_ok"] == "True" and row["visible_ok"] == "True"
    assert row["attempts"] == "1" and provider.calls == 1
    assert Decimal(row["cost_usd"]) > 0
    assert list(row) == RESULT_HEADER
    (cost_row,) = read_rows(tmp_path / "costs.csv")
    assert cost_row["issue_or_pr"] == "m0-builder_deepseek-t1_parse-r1"
    assert "1/1" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_wrong_then_right_uses_two_attempts(tmp_path: Path) -> None:
    provider = Scripted(
        [fenced("def parse_level(text):\n    return None\n"), fenced(reference("t1_parse"))]
    )
    assert run_main(tmp_path, provider, "t1_parse") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["attempts"] == "2" and row["hidden_ok"] == "True"


def test_always_wrong_fails_after_max_attempts(tmp_path: Path) -> None:
    provider = Scripted([fenced("def parse_level(text):\n    return None\n")])
    assert run_main(tmp_path, provider, "t1_parse") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["attempts"] == str(MAX_ATTEMPTS) and provider.calls == MAX_ATTEMPTS
    assert row["visible_ok"] == "False" and row["hidden_ok"] == "False"
    assert "n/a" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_reply_without_code_block_is_a_failure_not_a_crash(tmp_path: Path) -> None:
    provider = Scripted(["I think you should write a parser."])
    assert run_main(tmp_path, provider, "t1_parse") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["hidden_ok"] == "False" and row["note"] == "no code block"


def test_a_crashing_solution_is_a_failure_not_a_crash(tmp_path: Path) -> None:
    provider = Scripted([fenced("raise SystemExit(5)\n")])
    assert run_main(tmp_path, provider, "t2_move") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["hidden_ok"] == "False"


def test_cap_stops_before_any_call(tmp_path: Path) -> None:
    CostLog(tmp_path / "costs.csv").append(
        ref="m0-other-t1_parse-r1", role="builder", model="x", input_tokens=1, output_tokens=1,
        cost=Decimal("1.50"),
    )  # fmt: skip
    provider = Scripted([fenced(reference("t1_parse"))])
    assert run_main(tmp_path, provider, "t1_parse", ["--max-usd", "1.00"]) == 3
    assert provider.calls == 0


def test_only_m0_rows_count_toward_the_cap(tmp_path: Path) -> None:
    log = CostLog(tmp_path / "costs.csv")
    log.append(ref="pr-4", role="reviewer", model="x", input_tokens=1, output_tokens=1,
               cost=Decimal("5.00"))  # fmt: skip
    log.append(ref="m0-a-t1_parse-r1", role="builder", model="x", input_tokens=1, output_tokens=1,
               cost=Decimal("0.25"))  # fmt: skip
    assert m0_spent(tmp_path / "costs.csv") == Decimal("0.25")
    assert m0_spent(tmp_path / "missing.csv") == Decimal(0)


def test_monthly_budget_guard_still_applies(tmp_path: Path) -> None:
    provider = Scripted([fenced(reference("t1_parse"))])
    assert run_main(tmp_path, provider, "t1_parse", stop="0.000001") == 3
    assert provider.calls == 0


def test_unknown_task_is_a_usage_error(tmp_path: Path) -> None:
    assert run_main(tmp_path, Scripted(["x"]), "t9_nothing") == 2


def test_all_three_tasks_in_one_invocation(tmp_path: Path) -> None:
    class ByTask(Scripted):
        def complete(
            self, model: str, system: str | None, prompt: str, max_output_tokens: int
        ) -> ProviderResponse:
            self.calls += 1
            for name, filename in REF.items():
                if f"contents of `{filename}`" in prompt:
                    return ProviderResponse(fenced(reference(name)), 1000, 200)
            raise AssertionError("unknown prompt")

    provider = ByTask([])
    assert run_main(tmp_path, provider, ",".join(TASKS)) == 0
    rows = read_rows(tmp_path / "runs.csv")
    assert [r["task"] for r in rows] == list(TASKS)
    assert all(r["hidden_ok"] == "True" for r in rows)
    assert provider.calls == len(TASKS)


def test_extract_code_variants() -> None:
    assert extract_code("```python\nx = 1\n```") == "x = 1\n"
    assert extract_code("```\ny = 2\n```") == "y = 2\n"
    assert extract_code("no block") is None
    assert extract_code("```python\nfirst\n```\n```python\nsecond\n```") == "first\n"


def test_count_tests_parses_pytest_summaries() -> None:
    assert count_tests("3 failed, 11 passed in 0.12s") == (11, 3)
    assert count_tests("14 passed in 0.10s") == (14, 0)
    assert count_tests("1 error in 0.05s") == (0, 1)
    assert count_tests("no tests ran in 0.01s") == (0, 0)


def test_subprocess_environment_has_no_secrets(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secret")
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    env = clean_env(tmp_path)
    assert set(env) == {"PATH", "HOME", "PYTHONDONTWRITEBYTECODE"}
    assert "secret" not in env.values()


def test_summary_table_handles_no_results() -> None:
    assert "| all | 0 | 0/0 |" in summary_table([])


def test_generated_code_cannot_see_the_api_key(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DEEPSEEK_API_KEY", "super-secret")
    probe = 'import os\nassert os.environ.get("DEEPSEEK_API_KEY") is None\n'
    provider = Scripted([fenced(probe + reference("t1_parse"))])
    assert run_main(tmp_path, provider, "t1_parse") == 0
    (row,) = read_rows(tmp_path / "runs.csv")
    assert row["visible_ok"] == "True" and row["hidden_ok"] == "True"


def test_lint_summary_counts_rule_codes_without_code() -> None:
    from m0.run import lint_summary

    ruff_out = "x.py:1:1: E501 Line too long\nx.py:2:1: E501 Line too long\nx.py:3:5: F401 unused\n"
    assert lint_summary("ruff", ruff_out) == "ruff: E501x2 F401x1"
    mypy_out = "x.py:4: error: Missing return  [return]\nx.py:9: error: bad  [arg-type]\n"
    assert lint_summary("mypy", mypy_out) == "mypy: arg-typex1 returnx1"
    assert lint_summary("ruff", "All checks passed!") == ""


def test_ruff_is_called_with_concise_output(monkeypatch: pytest.MonkeyPatch) -> None:
    from m0 import run

    seen: list[list[str]] = []

    def fake(cmd: list[str], cwd: Path, **_: object) -> tuple[int, str]:
        seen.append(cmd)
        return 0, ""

    monkeypatch.setattr(run, "run_cmd", fake)
    run.check_with_output(run.TASKS["t5_deadlock"], "x = 1\n", "ruff")
    assert "--output-format" in seen[0] and "concise" in seen[0]
