import shutil
from pathlib import Path

import pytest

from factory import planner
from factory.cli import EXIT_CHECKS_FAILED, EXIT_ERROR, EXIT_OK, EXIT_PLAN_REFUSED, main
from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.planner import (
    PlannerError,
    apply_repair,
    check_issues,
    parse_blocks,
    render_prompt,
    run_plan,
    summary,
    write_plan,
)
from factory.providers import ProviderResponse
from factory.router import Router
from factory.validate_plan import Check, Mutant, Plan, ValidationResult

ROOT = Path(__file__).resolve().parents[2]
NAME = "demo_game"


class ScriptedProvider:
    """Returns the next scripted reply on every call, and remembers the prompts it was given."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.prompts.append(prompt)
        return ProviderResponse(self.replies.pop(0), 1000, 500)


def block(path: str, body: str) -> str:
    return f"=== FILE: {path} ===\n{body}\n=== END FILE ===\n"


def spec_reply(name: str = NAME) -> str:
    return block(f"games/{name}/GAME_SPEC.md", "## Level format\nspec") + block(
        "decisions.md", "- chose a thing"
    )


def reference_reply() -> str:
    names = ("__init__.py", "rules.py", "solver.py", "levels.py", "session.py")
    return "".join(block(f"reference/{n}", f"# {n}") for n in names)


def judges_reply() -> str:
    names = ("oracle.py", "test_rules.py", "test_solver.py", "test_levels.py", "test_session.py")
    body = "".join(block(f"tests/{n}", f"# {n}") for n in names)
    return body + block("levels/index.txt", "a 1") + block("levels/a.txt", "x")


def mutants_reply() -> str:
    text = "@@@ MUTANT rules.py\n@@@ OLD\n# rules.py\n@@@ NEW\n# changed\n@@@ END\n"
    return block("mutants.txt", text)


def issue(title: str, write: str, tests: str) -> str:
    return (
        f"{title}\n\nImplement the thing.\n\n## Files to write\n- games/{NAME}/{write}\n\n"
        f"## Context files\n- games/{NAME}/GAME_SPEC.md\n- engine/base.py\n\n"
        f"## Tests that must pass\n- tests/games/{NAME}/rules/{tests}\n"
    )


def issues_reply() -> str:
    pieces = [
        ("issues/01_rules.md", "rules", "rules.py", "test_rules.py"),
        ("issues/02_solver.md", "solver", "solver.py", "test_solver.py"),
        ("issues/03_levels.md", "levels", "levels.py", "test_levels.py"),
        ("issues/04_session.md", "session", "session.py", "test_session.py"),
    ]
    return "".join(block(path, issue(f"Demo: {t}", w, tst)) for path, t, w, tst in pieces)


def happy_replies() -> list[str]:
    return [spec_reply(), reference_reply(), judges_reply(), mutants_reply(), issues_reply()]


def make_router(log: Path, replies: list[str]) -> tuple[Router, ScriptedProvider]:
    provider = ScriptedProvider(replies)
    config = load_config(ROOT / "config" / "roles_mock.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    return Router(config, prices, CostLog(log), {"mock": provider}), provider


def passing(plan: Plan, repo: Path) -> ValidationResult:
    return ValidationResult(checks=[Check("fake", True)], killed=["k"])


def failing(plan: Plan, repo: Path) -> ValidationResult:
    return ValidationResult(checks=[Check("all tests pass on the reference", False, "boom")])


def test_parse_blocks_keeps_inner_fences_and_later_duplicates() -> None:
    text = (
        "noise\n=== FILE: a.md ===\n```py\nx\n```\n=== END FILE ===\n"
        + block("a.md", "second")
        + block("b", "y")
    )
    assert parse_blocks(text) == {"a.md": "second\n", "b": "y\n"}
    assert parse_blocks("=== FILE: a.md ===\n```py\nx\n```\n=== END FILE ===") == {
        "a.md": "```py\nx\n```\n"
    }


def test_render_prompt_is_single_pass() -> None:
    out = render_prompt("{a} and {b} and {c}", {"a": "{b}", "b": "B"})
    assert out == "{b} and B and {c}"


def test_happy_path_makes_five_calls_and_validates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "validate", passing)
    router, provider = make_router(tmp_path / "costs.csv", happy_replies())
    run = run_plan(router, "A game about  things.", ROOT, ref="plan-1")
    assert run.ok and run.name == NAME and run.sentence == "A game about things."
    assert len(run.completions) == 5 and run.repair_rounds == 0
    assert "chose a thing" in run.decisions
    # the tests step must not see the reference: that is the independence the design relies on
    tests_prompt = provider.prompts[2]
    assert "# rules.py" not in tests_prompt and "spec" in tests_prompt
    assert "# rules.py" in provider.prompts[3]  # the mutants step does see it
    assert len((tmp_path / "costs.csv").read_text(encoding="utf-8").splitlines()) == 6


def test_write_plan_and_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(planner, "validate", passing)
    router, _ = make_router(tmp_path / "costs.csv", happy_replies())
    run = run_plan(router, "A game.", ROOT, ref="plan-1")
    out = tmp_path / "repo"
    written = write_plan(run, out)
    for rel in (
        f"games/{NAME}/GAME_SPEC.md",
        f"games/{NAME}/level_data/index.txt",
        f"tests/games/{NAME}/__init__.py",
        f"tests/games/{NAME}/rules/test_rules.py",
        f"planner_runs/{NAME}/reference/rules.py.txt",
        f"planner_runs/{NAME}/mutants.json",
        f"planner_runs/{NAME}/issues/04_session.md",
        f"planner_runs/{NAME}/validation_report.md",
    ):
        assert rel in written and (out / rel).is_file(), rel
    assert not list(out.rglob("*.py")) or all(
        p.name.startswith(("test_", "oracle", "__init__")) for p in out.rglob("*.py")
    )
    text = summary(run, "mock-strong")
    assert "VALIDATION PASSED" in text and "chose a thing" in text and "cost $" in text
    assert "Game name chosen: `demo_game`" in text


def test_refusal_is_a_result_not_an_error(tmp_path: Path) -> None:
    router, provider = make_router(tmp_path / "costs.csv", ["REFUSE: it needs real time graphics"])
    run = run_plan(router, "A racing game.", ROOT, ref="plan-1")
    assert run.refused == "it needs real time graphics" and run.plan is None and not run.ok
    assert len(provider.prompts) == 1
    assert "planner refused" in summary(run, "mock-strong")


def test_name_clash_is_refused(tmp_path: Path) -> None:
    router, _ = make_router(tmp_path / "costs.csv", [spec_reply("sokoban")])
    with pytest.raises(PlannerError, match="already used"):
        run_plan(router, "A game.", ROOT, ref="plan-1")


@pytest.mark.parametrize("sentence", ["", "   ", "x" * 700])
def test_bad_sentences_cost_nothing(tmp_path: Path, sentence: str) -> None:
    router, provider = make_router(tmp_path / "costs.csv", [])
    with pytest.raises(PlannerError):
        run_plan(router, sentence, ROOT, ref="plan-1")
    assert provider.prompts == []


def test_missing_files_in_a_step_are_reported(tmp_path: Path) -> None:
    bad = block("reference/rules.py", "x")
    router, _ = make_router(tmp_path / "costs.csv", [spec_reply(), bad, bad])
    with pytest.raises(PlannerError, match="reference step did not return"):
        run_plan(router, "A game.", ROOT, ref="plan-1")


def test_unusable_mutants_text_is_reported(tmp_path: Path) -> None:
    replies = [spec_reply(), reference_reply(), judges_reply(), block("mutants.txt", "not mutants")]
    router, _ = make_router(tmp_path / "costs.csv", replies)
    with pytest.raises(PlannerError, match="mutants"):
        run_plan(router, "A game.", ROOT, ref="plan-1")


def test_unreadable_spec_reply_twice_shows_what_the_model_said(tmp_path: Path) -> None:
    reply = "Here is my plan in prose, no file blocks. " + "x" * 2000 + " THE-END"
    router, provider = make_router(tmp_path / "costs.csv", [reply, reply])
    with pytest.raises(PlannerError) as caught:
        run_plan(router, "A game.", ROOT, ref="plan-1")
    message = str(caught.value)
    assert "reply excerpt" in message and "Here is my plan in prose" in message
    assert "THE-END" in message and "characters left out" in message
    assert "0 line breaks" in message and "files it did return: none" in message
    assert "asked twice" in message and len(provider.prompts) == 2


def test_spec_reply_without_line_breaks_is_asked_for_again_and_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "validate", passing)
    one_line = spec_reply().replace("\n", " ")
    router, provider = make_router(tmp_path / "costs.csv", [one_line, *happy_replies()])
    run = run_plan(router, "A game.", ROOT, ref="plan-1")
    assert run.format_retries == 1 and run.name
    assert "could not be read" not in provider.prompts[0]
    assert (
        "could not be read" in provider.prompts[1] and "normal line breaks" in provider.prompts[1]
    )
    assert "Format retries (a reply could not be read and was asked for again): 1" in summary(
        run, "m"
    )


def test_missing_files_in_a_later_step_show_the_reply_too(tmp_path: Path) -> None:
    bad = block("reference/rules.py.txt", "# only one file")
    router, provider = make_router(tmp_path / "costs.csv", [spec_reply(), bad, bad])
    with pytest.raises(PlannerError) as caught:
        run_plan(router, "A game.", ROOT, ref="plan-1")
    assert "files it did return: reference/rules.py.txt" in str(caught.value)
    assert len(provider.prompts) == 3 and "could not be read" in provider.prompts[2]


def test_any_step_is_asked_again_once_when_its_reply_has_no_line_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "validate", passing)
    replies = happy_replies()
    # the tests step (3rd call) comes back on one line, then well formed
    replies = [*replies[:3], judges_reply().replace("\n", " "), *replies[3:]]
    replies[2], replies[3] = replies[3], replies[2]  # bad one first, good one second
    router, provider = make_router(tmp_path / "costs.csv", replies)
    run = run_plan(router, "A game.", ROOT, ref="plan-1")
    assert run.format_retries == 1 and len(provider.prompts) == 6
    assert "could not be read" in provider.prompts[3]
    assert "never joined into one long line" in planner.PLANNER_SYSTEM


def test_empty_reply_points_at_the_output_limit(tmp_path: Path) -> None:
    router, _ = make_router(tmp_path / "costs.csv", ["   "])
    with pytest.raises(PlannerError, match="max_output_tokens"):
        run_plan(router, "A game.", ROOT, ref="plan-1")


def test_one_repair_round_is_applied_then_revalidated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results = [failing, passing]

    def fake(plan: Plan, repo: Path) -> ValidationResult:
        return results.pop(0)(plan, repo)

    monkeypatch.setattr(planner, "validate", fake)
    repair = block("tests/test_rules.py", "# fixed test") + block("levels/b.txt", "y")
    router, provider = make_router(tmp_path / "costs.csv", [*happy_replies(), repair])
    run = run_plan(router, "A game.", ROOT, ref="plan-1")
    assert run.ok and run.repair_rounds == 1 and len(run.completions) == 6
    assert run.plan is not None
    assert run.plan.tests["test_rules.py"] == "# fixed test\n" and "b.txt" in run.plan.level_files
    assert "boom" in provider.prompts[5] and "# fixed test" not in provider.prompts[5]


def test_repair_is_limited_and_failure_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(planner, "validate", failing)
    router, provider = make_router(
        tmp_path / "costs.csv", [*happy_replies(), *[block("tests/oracle.py", "# o")] * 3]
    )
    run = run_plan(router, "A game.", ROOT, ref="plan-1")
    assert not run.ok and run.repair_rounds == 3 and len(provider.prompts) == 8
    assert "VALIDATION FAILED" in summary(run, "mock-strong")


def test_apply_repair_ignores_unknown_paths() -> None:
    plan = Plan(NAME, "s", {"index.txt": "a"}, {"oracle.py": "o"}, {"rules.py": "r"}, [])
    apply_repair(
        plan, {"evil/../x.py": "bad", "reference/other.py": "bad", "tests/other.py": "bad"}
    )
    assert plan.reference == {"rules.py": "r"} and plan.tests == {"oracle.py": "o"}
    apply_repair(plan, {"mutants.json": '[{"file": "rules.py", "old": "r", "new": "q"}]'})
    assert plan.mutants == [Mutant("rules.py", "r", "q")]
    apply_repair(plan, {"mutants.txt": "@@@ MUTANT rules.py\n@@@ OLD\nr\n@@@ NEW\nz\n@@@ END\n"})
    assert plan.mutants == [Mutant("rules.py", "r", "z")]


def test_check_issues_flags_bad_paths() -> None:
    plan = Plan(NAME, "s", {}, {"test_rules.py": ""}, {}, [])
    bad = dict.fromkeys(planner.ISSUE_FILES, issue("Demo", "rules.py", "test_rules.py"))
    assert check_issues(bad, plan, ROOT) == []
    bad["issues/01_rules.md"] = (
        "Demo\n\n## Files to write\n- games/other_game/rules.py\n\n## Context files\n- nowhere/missing.py\n\n"
        f"## Tests that must pass\n- tests/games/{NAME}/rules/test_other.py\n"
    )
    bad["issues/02_solver.md"] = "no sections at all"
    text = "\n".join(check_issues(bad, plan, ROOT))
    assert "outside games/demo_game/" in text and "does not exist" in text
    assert "not part of the plan" in text and "02_solver.md" in text


def copy_repo_parts(dest: Path) -> None:
    for rel in (
        "engine",
        "prompts",
        "games/sliding_puzzle",
        "tests/games/sliding_puzzle",
        "games/lights_out/__main__.py",
    ):
        source, target = ROOT / rel, dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(source, target)


def cli(tmp_path: Path, router: Router, repo: Path) -> int:
    (tmp_path / "sentence.txt").write_text("A game about things.", encoding="utf-8")
    return main(
        [
            "plan",
            "--ref", "plan-1",
            "--input", str(tmp_path / "sentence.txt"),
            "--output", str(tmp_path / "summary.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
            "--repo", str(repo),
        ],
        router=router,
    )  # fmt: skip


def test_cli_plan_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    copy_repo_parts(repo)
    monkeypatch.setattr(planner, "validate", passing)
    router, _ = make_router(tmp_path / "costs.csv", happy_replies())
    assert cli(tmp_path, router, repo) == EXIT_OK
    assert (repo / "games" / NAME / "GAME_SPEC.md").is_file()
    assert "VALIDATION PASSED" in (tmp_path / "summary.md").read_text(encoding="utf-8")

    router, _ = make_router(tmp_path / "costs2.csv", ["REFUSE: no"])
    assert cli(tmp_path, router, repo) == EXIT_PLAN_REFUSED

    monkeypatch.setattr(planner, "validate", failing)
    shutil.rmtree(repo / "games" / NAME)
    shutil.rmtree(repo / "tests" / "games" / NAME)
    router, _ = make_router(
        tmp_path / "costs3.csv", [*happy_replies(), *[block("tests/oracle.py", "x")] * 3]
    )
    assert cli(tmp_path, router, repo) == EXIT_CHECKS_FAILED

    (repo / "games" / "sokoban").mkdir()  # the name clash check looks at the working tree
    router, _ = make_router(tmp_path / "costs4.csv", [spec_reply("sokoban")])
    assert cli(tmp_path, router, repo) == EXIT_ERROR
    assert "planner failed" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_unsafe_level_file_names_are_refused(tmp_path: Path) -> None:
    bad = judges_reply() + block("levels/../../evil.txt", "x")
    router, _ = make_router(tmp_path / "costs.csv", [spec_reply(), reference_reply(), bad])
    with pytest.raises(PlannerError, match="unsafe names"):
        run_plan(router, "A game.", ROOT, ref="plan-1")


def test_repair_ignores_unsafe_level_names() -> None:
    plan = Plan(NAME, "s", {"index.txt": "a"}, {"oracle.py": "o"}, {"rules.py": "r"}, [])
    apply_repair(plan, {"levels/../x.txt": "bad", "levels/ok_1.txt": "fine"})
    assert set(plan.level_files) == {"index.txt", "ok_1.txt"}
