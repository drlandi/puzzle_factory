"""Automatic validation of a plan made by the planner (see docs/planner.md). No model is called here.

A plan is a spec, a level pack, judge tests with an independent oracle, a throwaway reference
implementation and a list of mutants (one-line breakages of the reference). The checks are the ones
that were done by hand for the sliding puzzle:

  1. the plan has every file and the spec has every section, in order;
  2. the tests skip cleanly while the game does not exist yet (CI stays green before the builder runs);
  3. the tests are ruff clean (CI runs ruff on the whole repository);
  4. the tests all pass against the reference, and fast;
  5. the reference's own level checker accepts the level pack;
  6. every mutant is a valid one-line change and makes the tests fail.

All generated code runs in a subprocess with a clean environment (no API keys, no tokens), in a
temporary copy of `engine/`. Nothing from the plan is imported into this process.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

NAME_RE = re.compile(r"[a-z][a-z0-9_]{1,30}")
LEVEL_FILE_RE = re.compile(r"[a-z0-9_]+\.txt")  # also what the loader accepts; blocks path tricks
SPEC_SECTIONS = (
    "level format", "state", "moves", "win", "serialization", "class", "solver", "levels", "playing",
)  # fmt: skip
REFERENCE_FILES = ("__init__.py", "rules.py", "solver.py", "levels.py", "session.py")
TEST_FILES = ("oracle.py", "test_rules.py", "test_solver.py", "test_levels.py", "test_session.py")
MIN_MUTANTS = 12
MAX_SUITE_SECONDS = 120.0
TAIL = 1500
TAIL_TESTS = 6000  # the all-tests-pass detail goes to the repair call, which needs every failure


@dataclass(frozen=True)
class Mutant:
    file: str  # name inside the reference, for example "rules.py"
    old: str  # must occur exactly once
    new: str


@dataclass
class Plan:
    name: str
    spec: str
    level_files: dict[str, str]  # file name -> text, includes index.txt
    tests: dict[str, str]  # file name -> text, written under tests/games/<name>/rules/
    reference: dict[str, str]  # file name -> text, NOT shipped as a game
    mutants: list[Mutant]


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class ValidationResult:
    checks: list[Check] = field(default_factory=list)
    killed: list[str] = field(default_factory=list)
    survivors: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    suite_seconds: float = 0.0

    @property
    def passed(self) -> bool:
        return all(check.ok for check in self.checks)

    def failures(self) -> str:
        """Text for a repair round: only what failed."""
        return "\n\n".join(f"{c.name}: {c.detail}" for c in self.checks if not c.ok)

    def to_markdown(self) -> str:
        lines = ["# Validation report", "", "| check | result | detail |", "|---|---|---|"]
        for check in self.checks:
            detail = check.detail.strip().replace("\n", " ")[:300].replace("|", "/")
            lines.append(f"| {check.name} | {'pass' if check.ok else '**FAIL**'} | {detail} |")
        lines += ["", f"Test suite against the reference: {self.suite_seconds:.1f} s."]
        lines += [
            "",
            (
                f"Mutants killed: {len(self.killed)}. Survived: {len(self.survivors)}. "
                f"Rejected as invalid: {len(self.rejected)}."
            ),
        ]
        for label, items in (("Survived", self.survivors), ("Rejected", self.rejected)):
            for item in items:
                lines.append(f"- {label}: {item}")
        return "\n".join(lines) + "\n"


def clean_env(home: Path) -> dict[str, str]:
    import os

    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}


def run(args: list[str], cwd: Path, timeout: float) -> tuple[int, str, float]:
    start = time.monotonic()
    try:
        done = subprocess.run(args, cwd=cwd, env=clean_env(cwd), capture_output=True, text=True,
                              timeout=timeout, check=False)  # fmt: skip
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout:.0f}s", time.monotonic() - start
    return done.returncode, done.stdout + done.stderr, time.monotonic() - start


def pytest_args(game: str) -> list[str]:
    return [sys.executable, "-m", "pytest", "-q", "--tb=short", "--no-header", "-p", "no:cacheprovider",
            f"tests/games/{game}"]  # fmt: skip


def spec_problems(plan: Plan) -> list[str]:
    problems = []
    if not NAME_RE.fullmatch(plan.name):
        problems.append(f"game name {plan.name!r} must be snake_case, 2 to 31 characters")
    headings = [h.lower() for h in re.findall(r"^#{2,3}\s+(.+)$", plan.spec, re.MULTILINE)]
    position = 0
    for keyword in SPEC_SECTIONS:
        found = next((i for i in range(position, len(headings)) if keyword in headings[i]), None)
        if found is None:
            problems.append(f"spec section missing or out of order: {keyword!r}")
        else:
            position = found + 1
    return problems


def file_problems(plan: Plan) -> list[str]:
    problems = [f"reference file missing: {n}" for n in REFERENCE_FILES if n not in plan.reference]
    problems += [f"test file missing: {n}" for n in TEST_FILES if n not in plan.tests]
    problems += [
        f"bad level file name: {n!r}" for n in plan.level_files if not LEVEL_FILE_RE.fullmatch(n)
    ]
    if "index.txt" not in plan.level_files:
        problems.append("level pack has no index.txt")
    if len([n for n in plan.level_files if n != "index.txt"]) < 6:
        problems.append("fewer than 6 levels")
    if "oracle" not in plan.tests.get("test_levels.py", "") or "oracle" not in plan.tests.get(
        "test_solver.py", ""
    ):
        problems.append("test_levels.py and test_solver.py must use the independent oracle module")
    for text_name, body in plan.tests.items():
        if text_name.startswith("test_") and "importorskip" not in body:
            problems.append(
                f"{text_name} has no pytest.importorskip (CI must stay green before the game exists)"
            )
    return problems


def make_workspace(plan: Plan, repo: Path, root: Path, *, with_reference: bool) -> None:
    shutil.copytree(repo / "engine", root / "engine", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(repo / "pyproject.toml", root / "pyproject.toml")
    game_dir = root / "games" / plan.name
    tests_dir = root / "tests" / "games" / plan.name / "rules"
    for package in (
        root / "games",
        root / "tests",
        root / "tests" / "games",
        tests_dir.parent,
        tests_dir,
    ):
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
    (game_dir / "level_data").mkdir(parents=True, exist_ok=True)
    (game_dir / "GAME_SPEC.md").write_text(plan.spec, encoding="utf-8")
    for name, text in plan.level_files.items():
        (game_dir / "level_data" / name).write_text(text, encoding="utf-8")
    for name, text in plan.tests.items():
        (tests_dir / name).write_text(text, encoding="utf-8")
    if with_reference:
        for name, text in plan.reference.items():
            (game_dir / name).write_text(text, encoding="utf-8")


def apply_mutant(text: str, mutant: Mutant) -> str | None:
    """The mutated text, or None if the mutant is not a valid one-place change."""
    if mutant.old == mutant.new or text.count(mutant.old) != 1:
        return None
    return text.replace(mutant.old, mutant.new, 1)


def validate(
    plan: Plan, repo: Path, *, suite_timeout: float = 300, mutant_timeout: float = 120
) -> ValidationResult:
    result = ValidationResult()
    problems = spec_problems(plan) + file_problems(plan)
    result.checks.append(Check("plan files and spec sections", not problems, "; ".join(problems)))
    if problems:
        return result

    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        before, after = tmp / "before", tmp / "after"
        before.mkdir()
        after.mkdir()

        # 2. skips cleanly without the game
        make_workspace(plan, repo, before, with_reference=False)
        code, out, _ = run(pytest_args(plan.name), before, suite_timeout)
        ok = (
            code in (0, 5)
            and "skipped" in out
            and "failed" not in out
            and "error" not in out.lower()
        )
        result.checks.append(
            Check("tests skip cleanly before the game exists", ok, "" if ok else out[-TAIL:])
        )

        # 3. ruff on the tests (autofix like the builder does, keep the fixed text)
        make_workspace(plan, repo, after, with_reference=True)
        tests_rel = f"tests/games/{plan.name}"
        run(["ruff", "check", "--fix", "--quiet", tests_rel], after, 60)
        tests_dir = after / "tests" / "games" / plan.name / "rules"
        for name in plan.tests:
            plan.tests[name] = (tests_dir / name).read_text(encoding="utf-8")
        code, out, _ = run(["ruff", "check", "--output-format", "concise", tests_rel], after, 60)
        result.checks.append(
            Check("tests are ruff clean", code == 0, "" if code == 0 else out[-TAIL:])
        )

        # 4. all tests pass on the reference
        code, out, seconds = run(pytest_args(plan.name), after, suite_timeout)
        result.suite_seconds = seconds
        ok = code == 0 and "passed" in out and "skipped" not in out and "xfailed" not in out
        result.checks.append(
            Check("all tests pass on the reference", ok, "" if ok else out[-TAIL_TESTS:])
        )
        result.checks.append(Check(f"suite runs in under {MAX_SUITE_SECONDS:.0f} s", seconds < MAX_SUITE_SECONDS,
                                   f"{seconds:.1f} s"))  # fmt: skip

        # 5. the reference's own level checker accepts the pack
        snippet = (
            f"from games.{plan.name}.levels import check_levels, load_levels\n"
            "problems = check_levels(load_levels())\n"
            "print('\\n'.join(problems) or 'OK')\n"
        )
        code, out, _ = run([sys.executable, "-c", snippet], after, 120)
        result.checks.append(
            Check(
                "reference accepts the level pack", code == 0 and out.strip() == "OK", out[-TAIL:]
            )
        )

        if not all(check.ok for check in result.checks):
            return result

        # 6. mutants
        game_dir = after / "games" / plan.name
        for mutant in plan.mutants:
            label = f"{mutant.file}: {mutant.old.strip()[:60]!r} -> {mutant.new.strip()[:60]!r}"
            original = plan.reference.get(mutant.file)
            mutated = apply_mutant(original, mutant) if original is not None else None
            if original is None or mutated is None:
                result.rejected.append(label)
                continue
            target = game_dir / mutant.file
            target.write_text(mutated, encoding="utf-8")
            code, _, _ = run(pytest_args(plan.name), after, mutant_timeout)
            target.write_text(original, encoding="utf-8")
            (result.killed if code != 0 else result.survivors).append(label)
        result.checks.append(Check(f"at least {MIN_MUTANTS} valid mutants", len(result.killed) + len(result.survivors) >= MIN_MUTANTS,
                                   f"{len(result.killed) + len(result.survivors)} valid, {len(result.rejected)} rejected"))  # fmt: skip
        result.checks.append(Check("every mutant is killed by the tests", not result.survivors,
                                   "; ".join(result.survivors)))  # fmt: skip
    return result


MUTANT_RE = re.compile(
    r"^@@@ MUTANT (\S+)[ \t]*\n@@@ OLD[ \t]*\n(.*?)^@@@ NEW[ \t]*\n(.*?)^@@@ END[ \t]*$",
    re.DOTALL | re.MULTILINE,
)


def parse_mutants_text(text: str) -> list[Mutant]:
    """Plain-text mutants (no escaping needed): `@@@ MUTANT file`, `@@@ OLD`, `@@@ NEW`, `@@@ END`."""
    found = MUTANT_RE.findall(text)
    declared = len(re.findall(r"^@@@ MUTANT ", text, re.MULTILINE))
    if not found or len(found) != declared:
        raise ValueError(f"expected {declared} well-formed mutants, could read {len(found)}")
    return [Mutant(f, o.removesuffix("\n"), n.removesuffix("\n")) for f, o, n in found]


def format_mutants(mutants: list[Mutant]) -> str:
    """The same plain-text format, to show mutants to a model."""
    return "\n".join(
        f"@@@ MUTANT {m.file}\n@@@ OLD\n{m.old}\n@@@ NEW\n{m.new}\n@@@ END" for m in mutants
    )


def load_mutants(text: str) -> list[Mutant]:
    """Parse the JSON list the planner writes: [{"file": ..., "old": ..., "new": ...}, ...]."""
    data = json.loads(text)
    return [Mutant(str(item["file"]), str(item["old"]), str(item["new"])) for item in data]
