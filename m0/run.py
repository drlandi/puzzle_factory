"""M0 builder benchmark runner.

For each (task, run) it asks the chosen builder role for one Python file, grades it with the
visible tests (up to 3 attempts, the model sees failures of visible tests only) and then once with
the hidden tests, plus ruff and mypy. One CSV row per run. All model calls go through the router,
so the budget guard and the cost log always apply; on top of that a hard cap (default $3.00) limits
what this benchmark alone may spend.

    python -m m0.run --role builder_deepseek --tasks t1_parse,t2_move,t3_undo --runs 1 \
        --max-usd 1.00 --config config/m0.toml --cost-log costs.csv --results m0_runs.csv

Exit codes: 0 finished, 2 configuration error, 3 stopped by a budget or run limit.
"""

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from factory.errors import BudgetExceededError, FactoryError, RunLimitExceededError
from factory.router import Router, build_router

ROOT = Path(__file__).resolve().parents[1]
M0_DIR = ROOT / "m0"
REF_PREFIX = "m0-"  # every cost-log row written by this runner has a ref starting with this
MAX_ATTEMPTS = 3
TEST_TIMEOUT_SECONDS = 60
MAX_FEEDBACK_CHARS = 2500
DEFAULT_MAX_USD = Decimal("3.00")

RESULT_HEADER = [
    "timestamp", "role", "model", "task", "run", "attempts", "visible_ok", "hidden_ok",
    "hidden_passed", "hidden_failed", "ruff_ok", "mypy_ok", "input_tokens", "output_tokens",
    "cost_usd", "seconds", "note",
]  # fmt: skip

SYSTEM_PROMPT = (
    "You are a careful Python engineer. You write one complete file, standard library only, "
    "with type hints, no printing and no extra files."
)


@dataclass(frozen=True)
class Task:
    name: str
    filename: str  # the file the builder must write
    given: tuple[str, ...]  # files copied from m0/given or m0/reference into the work dir


TASKS: dict[str, Task] = {
    "t1_parse": Task("t1_parse", "parse.py", ("state.py",)),
    "t2_move": Task("t2_move", "moves.py", ("state.py", "parse.py")),
    "t3_undo": Task("t3_undo", "undo.py", ("state.py", "parse.py", "moves.py")),
    "t4_solver": Task("t4_solver", "solver.py", ("state.py", "parse.py", "moves.py")),
    "t5_deadlock": Task("t5_deadlock", "deadlock.py", ("state.py", "parse.py")),
}


@dataclass(frozen=True)
class RunResult:
    role: str
    model: str
    task: str
    run: int
    attempts: int
    visible_ok: bool
    hidden_ok: bool
    hidden_passed: int
    hidden_failed: int
    ruff_ok: bool | None
    mypy_ok: bool | None
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    seconds: float
    note: str = ""


def given_source(name: str) -> str:
    """Text of a provided file (state.py from m0/given, the others from m0/reference)."""
    folder = "given" if name == "state.py" else "reference"
    return (M0_DIR / folder / name).read_text(encoding="utf-8")


def stage(task: Task, solution: str | None, work: Path) -> None:
    """Fill `work` with the provided files and (optionally) the builder's file."""
    for name in task.given:
        (work / name).write_text(given_source(name), encoding="utf-8")
    if solution is not None:
        (work / task.filename).write_text(solution, encoding="utf-8")


def clean_env(home: Path) -> dict[str, str]:
    """Environment for running untrusted generated code: no API keys, no tokens."""
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def run_cmd(args: list[str], cwd: Path) -> tuple[int, str]:
    try:
        done = subprocess.run(
            args,
            cwd=cwd,
            env=clean_env(cwd),
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {TEST_TIMEOUT_SECONDS}s"
    return done.returncode, (done.stdout + done.stderr)


def count_tests(output: str) -> tuple[int, int]:
    """(passed, failed) from pytest's summary line; errors count as failed."""
    passed = sum(int(n) for n in re.findall(r"(\d+) passed", output))
    failed = sum(int(n) for n in re.findall(r"(\d+) (?:failed|error)", output))
    return passed, failed


def run_pytest(task: Task, solution: str, test_name: str) -> tuple[bool, int, int, str]:
    """Run one test file against the solution in a fresh temp dir."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stage(task, solution, work)
        shutil.copy(M0_DIR / "tasks" / task.name / test_name, work / test_name)
        code, output = run_cmd(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header",
             "-o", "addopts=", test_name],
            work,
        )  # fmt: skip
    passed, failed = count_tests(output)
    return code == 0 and passed > 0, passed, failed, output


def check_with_output(task: Task, solution: str, tool: str) -> tuple[bool | None, str]:
    """ruff or mypy on the solution: (ok, raw output). ok None means the tool is not installed."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        stage(task, solution, work)
        if tool == "ruff":
            cmd = [sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache",
                   "--output-format", "concise", task.filename]  # fmt: skip
        else:
            cmd = [sys.executable, "-m", "mypy", "--strict", "--cache-dir", str(work / ".mc"),
                   task.filename]  # fmt: skip
        code, output = run_cmd(cmd, work)
    if "No module named" in output:
        return None, output
    return code == 0, output


def run_checker(task: Task, solution: str, tool: str) -> bool | None:
    """ruff or mypy on the solution. None means the tool is not installed here."""
    return check_with_output(task, solution, tool)[0]


def lint_summary(tool: str, output: str) -> str:
    """Short, code-free reason for a failed check: rule codes (ruff) or error codes (mypy), counted."""
    if tool == "ruff":
        found = re.findall(r"^[\w./-]+:\d+:\d+: ([A-Z]+\d+)", output, re.MULTILINE)
    else:
        found = re.findall(r"\[([a-z-]+)\]\s*$", output, re.MULTILINE)
    if not found:
        return ""
    counts: dict[str, int] = {}
    for item in found:
        counts[item] = counts.get(item, 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    return f"{tool}: " + " ".join(f"{name}x{n}" for name, n in top)


def extract_code(reply: str) -> str | None:
    """First fenced code block in the reply, or None."""
    match = re.search(r"```(?:python|py)?[ \t]*\n(.*?)```", reply, re.DOTALL)
    return match.group(1) if match else None


def build_prompt(task: Task, previous: str | None, feedback: str | None) -> str:
    text = (M0_DIR / "tasks" / task.name / "task.md").read_text(encoding="utf-8")
    parts = [text, "\n## Files already provided (do not rewrite them)\n"]
    for name in task.given:
        parts.append(f"### {name}\n```python\n{given_source(name)}```\n")
    visible = (M0_DIR / "tasks" / task.name / "test_visible.py").read_text(encoding="utf-8")
    parts.append(
        "\n## Visible tests\nYour code must pass these. A larger set of hidden tests "
        f"will also be run.\n```python\n{visible}```\n"
    )
    if previous is not None:
        parts.append(
            f"\n## Your previous attempt\n```python\n{previous}```\n"
            f"\n## Result of the visible tests on it\n```\n{(feedback or '')[:MAX_FEEDBACK_CHARS]}\n```\n"
            "Fix the problems."
        )
    parts.append(
        f"\n## Output format\nReply with ONE fenced python block that contains the complete "
        f"contents of `{task.filename}`. Nothing outside the block matters."
    )
    return "".join(parts)


def run_one(
    router: Router, role: str, model: str, task: Task, index: int, clock: Callable[[], float]
) -> RunResult:
    """One benchmark run: up to MAX_ATTEMPTS model calls, then the hidden tests once."""
    started = clock()
    ref = f"{REF_PREFIX}{role}-{task.name}-r{index}"
    previous: str | None = None
    feedback: str | None = None
    code: str | None = None
    visible_ok = False
    attempts = 0
    tokens_in = tokens_out = 0
    cost = Decimal(0)
    note = ""
    for _ in range(MAX_ATTEMPTS):
        attempts += 1
        done = router.call(role, build_prompt(task, previous, feedback), ref=ref,
                           system=SYSTEM_PROMPT)  # fmt: skip
        tokens_in += done.input_tokens
        tokens_out += done.output_tokens
        cost += done.cost_usd
        code = extract_code(done.text)
        if code is None:
            previous, feedback = done.text[:3000], "No fenced python block was found in the reply."
            note = "no code block"
            continue
        note = ""
        visible_ok, _passed, _failed, output = run_pytest(task, code, "test_visible.py")
        if visible_ok:
            break
        previous, feedback = code, output
    hidden_ok, hidden_passed, hidden_failed = False, 0, 0
    ruff_ok: bool | None = None
    mypy_ok: bool | None = None
    if code is not None:
        hidden_ok, hidden_passed, hidden_failed, _ = run_pytest(task, code, "test_hidden.py")
        ruff_ok, ruff_out = check_with_output(task, code, "ruff")
        mypy_ok, mypy_out = check_with_output(task, code, "mypy")
        reasons = [
            lint_summary(tool, out)
            for tool, ok, out in (("ruff", ruff_ok, ruff_out), ("mypy", mypy_ok, mypy_out))
            if ok is False
        ]
        note = "; ".join(x for x in [note, *reasons] if x)
    return RunResult(
        role, model, task.name, index, attempts, visible_ok, hidden_ok, hidden_passed,
        hidden_failed, ruff_ok, mypy_ok, tokens_in, tokens_out, cost, clock() - started, note,
    )  # fmt: skip


def m0_spent(cost_log: Path) -> Decimal:
    """Total cost of every logged call that belongs to this benchmark (ref starts with m0-)."""
    if not cost_log.exists():
        return Decimal(0)
    total = Decimal(0)
    with cost_log.open("r", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["issue_or_pr"].startswith(REF_PREFIX):
                total += Decimal(row["cost_usd"])
    return total


def append_result(path: Path, result: RunResult, stamp: str) -> None:
    new_file = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new_file:
            writer.writerow(RESULT_HEADER)
        writer.writerow([
            stamp, result.role, result.model, result.task, result.run, result.attempts,
            result.visible_ok, result.hidden_ok, result.hidden_passed, result.hidden_failed,
            "" if result.ruff_ok is None else result.ruff_ok,
            "" if result.mypy_ok is None else result.mypy_ok,
            result.input_tokens, result.output_tokens, result.cost_usd,
            f"{result.seconds:.1f}", result.note,
        ])  # fmt: skip


def summary_table(results: Sequence[RunResult]) -> str:
    """Markdown table: per task, hidden passes and cost per accepted solution."""
    lines = [
        "| task | runs | hidden pass | total cost USD | cost per accepted USD |",
        "|---|---|---|---|---|",
    ]
    total_cost = Decimal(0)
    total_pass = 0
    for name in TASKS:
        rows = [r for r in results if r.task == name]
        if not rows:
            continue
        passes = sum(1 for r in rows if r.hidden_ok)
        cost = sum((r.cost_usd for r in rows), Decimal(0))
        total_cost += cost
        total_pass += passes
        per = f"{cost / passes:.6f}" if passes else "n/a (no accepted run)"
        lines.append(f"| {name} | {len(rows)} | {passes}/{len(rows)} | {cost} | {per} |")
    per_all = f"{total_cost / total_pass:.6f}" if total_pass else "n/a (no accepted run)"
    lines.append(f"| all | {len(results)} | {total_pass}/{len(results)} | {total_cost} | {per_all} |")
    return "\n".join(lines)


def main(
    argv: Sequence[str] | None = None,
    router_factory: Callable[[], Router] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    parser = argparse.ArgumentParser(prog="m0.run")
    parser.add_argument("--role", required=True)
    parser.add_argument("--tasks", default=",".join(TASKS))
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--max-usd", type=Decimal, default=DEFAULT_MAX_USD)
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "m0.toml")
    parser.add_argument("--prices", type=Path, default=ROOT / "config" / "prices.toml")
    parser.add_argument("--cost-log", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args(argv)

    names = [n.strip() for n in args.tasks.split(",") if n.strip()]
    unknown = [n for n in names if n not in TASKS]
    if unknown or args.runs < 1:
        print(f"error: unknown task(s) {unknown} or bad --runs", file=sys.stderr)
        return 2

    def new_router() -> Router:
        if router_factory is not None:
            return router_factory()
        return build_router(args.config, args.prices, args.cost_log, only_role=args.role)

    results: list[RunResult] = []
    stopped = False
    try:
        model = new_router().model_of(args.role)
        for name in names:
            for index in range(1, args.runs + 1):
                spent = m0_spent(args.cost_log)
                if spent >= args.max_usd:
                    print(f"stop: benchmark cap reached (${spent} of ${args.max_usd})")
                    stopped = True
                    break
                result = run_one(new_router(), args.role, model, TASKS[name], index, clock)
                results.append(result)
                stamp = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
                append_result(args.results, result, stamp)
                print(f"{name} run {index}: hidden_ok={result.hidden_ok} cost=${result.cost_usd}")
            if stopped:
                break
    except (BudgetExceededError, RunLimitExceededError) as error:
        print(f"refused: {error}", file=sys.stderr)
        stopped = True
    except FactoryError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    table = summary_table(results)
    print(table)
    if args.summary is not None:
        note = "\n\n**Stopped early (cap or budget).**" if stopped else ""
        args.summary.write_text("### M0 builder runs\n\n" + table + note + "\n", encoding="utf-8")
    return 3 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
