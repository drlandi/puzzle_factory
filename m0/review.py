"""M0 reviewer benchmark (seeded-bug test, see docs/M0_BENCHMARK_PLAN.md section 5).

Eight pull-request diffs: six contain one realistic bug each (found by the hidden tests of the
builder benchmark), two are correct code with a harmless rewrite. The candidate reviewer sees the
task statement, the unchanged given files and the diff, never the tests, and answers with the
factory's own review prompt. Scoring is automatic:

* flagged  - the verdict line says REQUEST CHANGES
* located  - flagged AND the reply names the function that contains the bug (strict detection)
* false alarm - a clean diff that is flagged

    python -m m0.review --role reviewer_haiku --runs 1 --max-usd 1.00 --config config/m0.toml \
        --cost-log costs.csv --results m0_reviews.csv

Exit codes: 0 finished, 2 configuration error, 3 stopped by a budget or run limit.
"""

import argparse
import csv
import difflib
import re
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from factory.cli import REVIEW_SYSTEM
from factory.errors import BudgetExceededError, FactoryError, RunLimitExceededError
from factory.router import Router, build_router
from m0.run import DEFAULT_MAX_USD, M0_DIR, ROOT, TASKS, given_source, m0_spent

REF_PREFIX = "m0-review-"  # starts with "m0-", so the benchmark cap counts these rows too
MIN_DETECTED = 5
MAX_FALSE_ALARMS = 1

REFERENCE_FILE = {
    "t1_parse": "parse.py",
    "t2_move": "moves.py",
    "t3_undo": "undo.py",
    "t4_solver": "solver.py",
    "t5_deadlock": "deadlock.py",
}


@dataclass(frozen=True)
class Case:
    name: str
    task: str
    edits: tuple[tuple[str, str], ...]  # (find, replace) applied to the reference solution
    bug_in: tuple[str, ...]  # words that locate the bug; empty for a clean case

    @property
    def is_clean(self) -> bool:
        return not self.bug_in


CASES: tuple[Case, ...] = (
    Case("bug_push_into_box", "t2_move", (("or beyond in boxes", ""),), ("apply_move",)),
    Case(
        "bug_undo_stores_new_state",
        "t3_undo",
        (
            (
                "        self._history.append(self._state)\n        self._state = new\n",
                "        self._history.append(new)\n        self._state = new\n",
            ),
        ),
        ("move", "history"),
    ),
    Case(
        "bug_not_shortest",
        "t4_solver",
        (("queue.popleft()", "queue.pop()"),),
        ("solve", "popleft", "queue"),
    ),
    Case(
        "bug_dead_squares_ignores_player_side",
        "t5_deadlock",
        (("if ahead in alive and behind in floor:", "if ahead in alive:"),),
        ("dead_squares", "behind"),
    ),
    Case(
        "bug_parse_swaps_row_col",
        "t1_parse",
        (("players.append((r, c))", "players.append((c, r))"),),
        ("parse_level", "players"),
    ),
    Case(
        "bug_is_won_any",
        "t2_move",
        (
            (
                "return all(box in state.goals for box in state.boxes)",
                "return any(box in state.goals for box in state.boxes)",
            ),
        ),
        ("is_won",),
    ),
    Case(
        "clean_inside_refactor",
        "t2_move",
        (
            (
                "    return 0 <= cell[0] < state.height and 0 <= cell[1] < state.width",
                "    row, col = cell\n    return 0 <= row < state.height and 0 <= col < state.width",
            ),
        ),
        (),
    ),
    Case(
        "clean_solver_tuple_moves",
        "t4_solver",
        (('for move in "UDLR":', 'for move in ("U", "D", "L", "R"):'),),
        (),
    ),
)

RESULT_HEADER = [
    "timestamp", "role", "model", "case", "kind", "run", "verdict", "flagged", "located",
    "input_tokens", "output_tokens", "cost_usd", "seconds",
]  # fmt: skip


def case_source(case: Case) -> str:
    """The reference solution with this case's edits applied."""
    code = (M0_DIR / "reference" / REFERENCE_FILE[case.task]).read_text(encoding="utf-8")
    for old, new in case.edits:
        if old not in code:
            raise ValueError(f"case {case.name} is stale: {old!r} not found")
        code = code.replace(old, new, 1)
    return code


def make_diff(filename: str, source: str) -> str:
    """A unified diff that adds one new file."""
    lines = source.splitlines(keepends=True)
    body = difflib.unified_diff([], lines, fromfile="/dev/null", tofile=f"b/{filename}", n=0)
    return "".join(line if line.endswith("\n") else line + "\n" for line in body)


def build_review_prompt(case: Case) -> str:
    task = TASKS[case.task]
    statement = (M0_DIR / "tasks" / task.name / "task.md").read_text(encoding="utf-8")
    parts = [
        "Review this pull request.\n\n## Pull request description\n",
        statement,
        "\n## Existing files in the repository (not part of the diff)\n",
    ]
    for name in task.given:
        parts.append(f"### {name}\n```python\n{given_source(name)}```\n")
    parts.append("\n## Diff\n```diff\n" + make_diff(task.filename, case_source(case)) + "```\n")
    return "".join(parts)


def parse_verdict(reply: str) -> str:
    """APPROVE, REQUEST CHANGES, or UNCLEAR, from whichever appears first near the top."""
    head = reply[:400].lower()
    request = head.find("request changes")
    approve = head.find("approve")
    if request == -1 and approve == -1:
        return "UNCLEAR"
    if request == -1:
        return "APPROVE"
    if approve == -1 or request < approve:
        return "REQUEST CHANGES"
    return "APPROVE"


def names_the_bug(reply: str, words: Sequence[str]) -> bool:
    lowered = reply.lower()
    return any(re.search(rf"\b{re.escape(word.lower())}\b", lowered) for word in words)


@dataclass(frozen=True)
class ReviewResult:
    role: str
    model: str
    case: str
    kind: str
    run: int
    verdict: str
    flagged: bool
    located: bool
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    seconds: float


def review_one(
    router: Router, role: str, model: str, case: Case, index: int, clock: Callable[[], float]
) -> ReviewResult:
    started = clock()
    ref = f"{REF_PREFIX}{role}-{case.name}-r{index}"
    done = router.call(role, build_review_prompt(case), ref=ref, system=REVIEW_SYSTEM)
    verdict = parse_verdict(done.text)
    flagged = verdict == "REQUEST CHANGES"
    located = flagged and not case.is_clean and names_the_bug(done.text, case.bug_in)
    return ReviewResult(
        role, model, case.name, "clean" if case.is_clean else "bug", index, verdict, flagged,
        located, done.input_tokens, done.output_tokens, done.cost_usd, clock() - started,
    )  # fmt: skip


def append_result(path: Path, result: ReviewResult, stamp: str) -> None:
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(RESULT_HEADER)
        writer.writerow([
            stamp, result.role, result.model, result.case, result.kind, result.run, result.verdict,
            result.flagged, result.located, result.input_tokens, result.output_tokens,
            result.cost_usd, f"{result.seconds:.1f}",
        ])  # fmt: skip


def summary_text(results: Sequence[ReviewResult]) -> str:
    bugs = [r for r in results if r.kind == "bug"]
    clean = [r for r in results if r.kind == "clean"]
    detected_loose = sum(r.flagged for r in bugs)
    detected_strict = sum(r.located for r in bugs)
    false_alarms = sum(r.flagged for r in clean)
    total = sum((r.cost_usd for r in results), Decimal(0))
    per_review = f"{total / len(results):.6f}" if results else "n/a"
    complete = len(bugs) >= 6 and len(clean) >= 2 and len(bugs) % 6 == 0
    verdict = ""
    if complete and len(results) == len(CASES):  # a single pass over all eight cases
        passed = detected_strict >= MIN_DETECTED and false_alarms <= MAX_FALSE_ALARMS
        verdict = (
            f"\n\nPass rule (strict detection >= {MIN_DETECTED}, false alarms <= {MAX_FALSE_ALARMS}): "
            + ("**PASS**" if passed else "**FAIL**")
        )
    lines = [
        "| bugs flagged | bugs flagged and located | false alarms | total cost USD | cost per review USD |",
        "|---|---|---|---|---|",
        (
            f"| {detected_loose}/{len(bugs)} | {detected_strict}/{len(bugs)} "
            f"| {false_alarms}/{len(clean)} | {total} | {per_review} |"
        ),
    ]
    return "\n".join(lines) + verdict


def main(
    argv: Sequence[str] | None = None,
    router_factory: Callable[[], Router] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    parser = argparse.ArgumentParser(prog="m0.review")
    parser.add_argument("--role", required=True)
    parser.add_argument("--runs", type=int, default=1, help="passes over all eight cases")
    parser.add_argument("--max-usd", type=Decimal, default=DEFAULT_MAX_USD)
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "m0.toml")
    parser.add_argument("--prices", type=Path, default=ROOT / "config" / "prices.toml")
    parser.add_argument("--cost-log", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args(argv)
    if args.runs < 1:
        print("error: bad --runs", file=sys.stderr)
        return 2

    def new_router() -> Router:
        if router_factory is not None:
            return router_factory()
        return build_router(args.config, args.prices, args.cost_log, only_role=args.role)

    results: list[ReviewResult] = []
    stopped = False
    try:
        model = new_router().model_of(args.role)
        for index in range(1, args.runs + 1):
            for case in CASES:
                spent = m0_spent(args.cost_log)
                if spent >= args.max_usd:
                    print(f"stop: benchmark cap reached (${spent} of ${args.max_usd})")
                    stopped = True
                    break
                result = review_one(new_router(), args.role, model, case, index, clock)
                results.append(result)
                stamp = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
                append_result(args.results, result, stamp)
                print(
                    f"{case.name} run {index}: verdict={result.verdict} located={result.located} cost=${result.cost_usd}"
                )
            if stopped:
                break
    except (BudgetExceededError, RunLimitExceededError) as error:
        print(f"refused: {error}", file=sys.stderr)
        stopped = True
    except FactoryError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    text = summary_text(results)
    print(text)
    if args.summary is not None:
        note = "\n\n**Stopped early (cap or budget).**" if stopped else ""
        args.summary.write_text("### M0 reviewer runs\n\n" + text + note + "\n", encoding="utf-8")
    return 3 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
