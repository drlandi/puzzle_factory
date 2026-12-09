"""The code builder: turns an approved issue into files, checks them, and reports honestly.

Flow (see docs/builder.md):
  issue text -> parse_issue -> model call(s) -> parse_reply -> write files -> run checks -> BuildResult

Safety rules enforced here, not in the prompt:
  * the model may only write the files the issue lists, and only under ALLOWED_PREFIXES;
  * paths in PROTECTED are never writable (the Game interface, for example);
  * model-written code runs in a subprocess with a clean environment (no API keys, no tokens);
  * the number of model calls is capped (MAX_ATTEMPTS) and every call goes through the router,
    so the budget guard and the cost log always apply.
"""

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path, PurePosixPath

from .router import Router

ALLOWED_PREFIXES = ("engine/", "games/", "generators/")
PROTECTED = ("engine/base.py",)
MAX_ATTEMPTS = 3
FALLBACK_ROLE = "builder_fallback"  # used only when the builder's provider stays unavailable
CHECK_TIMEOUT_SECONDS = 120
MAX_CONTEXT_CHARS = 20_000  # per context file
MAX_FEEDBACK_CHARS = 3_000

BUILD_CODE_SYSTEM = (
    "You are a careful Python engineer on a small project. Python 3.12, type hints everywhere "
    "(mypy strict), ruff clean, no I/O in rules code, no new dependencies. Write ONLY the files the "
    "issue asks for. Never change tests."
)

SECTIONS = {
    "files to write": "write_files",
    "context files": "context_files",
    "tests that must pass": "test_files",
}


class IssueError(ValueError):
    """The issue is not in the format the builder needs. Nothing was spent."""


@dataclass(frozen=True)
class IssueSpec:
    title: str
    text: str
    write_files: tuple[str, ...]
    context_files: tuple[str, ...]
    test_files: tuple[str, ...]


@dataclass
class Attempt:
    number: int
    cost_usd: Decimal
    input_tokens: int
    output_tokens: int
    problem: str  # empty when this attempt passed every check
    model: str = (
        ""  # the model that answered (the fallback's name when the builder was unavailable)
    )


@dataclass
class BuildResult:
    passed: bool
    attempts: list[Attempt] = field(default_factory=list)
    written: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def cost_usd(self) -> Decimal:
        return sum((a.cost_usd for a in self.attempts), Decimal(0))


def check_path(path: str, *, writable: bool) -> str:
    """Normalise one path from the issue; refuse anything outside the repo or not allowed."""
    pure = PurePosixPath(path.strip().strip("`"))
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        raise IssueError(f"unsafe path in the issue: {path!r}")
    clean = pure.as_posix()
    if writable:
        if clean in PROTECTED or not clean.startswith(ALLOWED_PREFIXES):
            raise IssueError(f"the builder may not write {clean!r}")
        if not clean.endswith(".py") and not clean.endswith(".md"):
            raise IssueError(f"only .py and .md files may be written, not {clean!r}")
    return clean


def parse_issue(text: str) -> IssueSpec:
    """Read the three bullet-list sections from the issue. The first line is the title."""
    lines = text.splitlines()
    title = lines[0].strip() if lines else ""
    found: dict[str, list[str]] = {name: [] for name in SECTIONS.values()}
    current: str | None = None
    for line in lines[1:]:
        heading = re.match(r"#+\s*(.+?)\s*$", line)
        if heading:
            current = SECTIONS.get(heading.group(1).strip().lower())
            continue
        bullet = re.match(r"\s*[-*]\s+(\S.*?)\s*$", line)
        if bullet and current:
            found[current].append(bullet.group(1))
    writes = tuple(check_path(p, writable=True) for p in found["write_files"])
    contexts = tuple(check_path(p, writable=False) for p in found["context_files"])
    tests = tuple(check_path(p, writable=False) for p in found["test_files"])
    if not writes:
        raise IssueError("section '## Files to write' is missing or empty")
    if not tests:
        raise IssueError("section '## Tests that must pass' is missing or empty")
    return IssueSpec(title, text, writes, contexts, tests)


def read_repo_file(root: Path, rel: str, limit: int | None = None) -> str:
    path = root / rel
    if not path.is_file():
        raise IssueError(f"file named in the issue does not exist: {rel}")
    text = path.read_text(encoding="utf-8", errors="replace")
    if limit is not None and len(text) > limit:
        return text[:limit] + "\n[file truncated by the factory]\n"
    return text


def build_prompt(spec: IssueSpec, root: Path, previous: dict[str, str] | None,
                 feedback: str | None) -> str:  # fmt: skip
    parts = [f"## Issue\n\n{spec.text}\n"]
    for rel in spec.context_files:
        parts.append(
            f"\n## Context file: {rel}\n```\n{read_repo_file(root, rel, MAX_CONTEXT_CHARS)}```\n"
        )
    for rel in spec.test_files:
        parts.append(
            f"\n## Test that must pass: {rel}\n```python\n{read_repo_file(root, rel, MAX_CONTEXT_CHARS)}```\n"
        )
    if previous is not None:
        for rel, code in previous.items():
            parts.append(f"\n## Your previous version of {rel}\n```python\n{code}```\n")
        parts.append(
            f"\n## Result of the checks on it\n```\n{(feedback or '')[:MAX_FEEDBACK_CHARS]}\n```\nFix the problems.\n"
        )
    names = ", ".join(spec.write_files)
    parts.append(
        "\n## Output format\nFor EACH of these files: " + names + "\n"
        "write a line `FILE: <path>` and directly under it ONE fenced code block with the complete file. "
        "Write nothing else that matters."
    )
    return "".join(parts)


def parse_reply(reply: str, spec: IssueSpec) -> tuple[dict[str, str], str]:
    """Return (files found, problem text). Problem is empty when every requested file is present."""
    files: dict[str, str] = {}
    unexpected: list[str] = []
    for match in re.finditer(
        r"FILE:\s*`?(\S+?)`?[ \t]*\n```[a-zA-Z]*[ \t]*\n(.*?)```", reply, re.DOTALL
    ):
        path, body = match.group(1), match.group(2)
        if path in spec.write_files:
            files[path] = body
        else:
            unexpected.append(path)
    problems = []
    missing = [p for p in spec.write_files if p not in files]
    if missing:
        problems.append(
            "missing files (use `FILE: <path>` then a fenced block): " + ", ".join(missing)
        )
    if unexpected:
        problems.append("ignored files you may not write: " + ", ".join(unexpected))
    return files, "; ".join(problems)


def clean_env(home: Path) -> dict[str, str]:
    """Environment for running model-written code: no API keys, no tokens."""
    return {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}


def run_cmd(args: list[str], cwd: Path) -> tuple[int, str]:
    try:
        done = subprocess.run(args, cwd=cwd, env=clean_env(cwd), capture_output=True, text=True,
                              timeout=CHECK_TIMEOUT_SECONDS, check=False)  # fmt: skip
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {CHECK_TIMEOUT_SECONDS}s"
    return done.returncode, done.stdout + done.stderr


def run_checks(spec: IssueSpec, root: Path) -> str:
    """Autofix cosmetic lint, then run ruff, mypy and the issue's tests. Empty string = all passed."""
    py = sys.executable
    files = [p for p in spec.write_files if p.endswith(".py")]
    run_cmd(["ruff", "check", "--fix", "--quiet", *files], root)  # import order etc.
    problems: list[str] = []
    for name, args in (
        ("ruff", ["ruff", "check", "--output-format", "concise", "."]),  # whole repo, like CI
        ("mypy", ["mypy"]),  # uses the project config, like CI
        ("pytest", [py, "-m", "pytest", "-q", "-x", "--no-header", *spec.test_files]),
    ):
        code, output = run_cmd(args, root)
        if (
            name == "pytest"
            and code == 0
            and ("skipped" in output or "xfailed" in output or "passed" not in output)
        ):
            code, output = (
                1,
                "tests were skipped, expected-to-fail, or none ran (is the module name right?)\n"
                + output,
            )
        if code != 0:
            problems.append(f"{name} failed:\n{output.strip()[-MAX_FEEDBACK_CHARS:]}")
    return "\n\n".join(problems)


def run_build(router: Router, spec: IssueSpec, root: Path, *, ref: str,
              max_attempts: int = MAX_ATTEMPTS) -> BuildResult:  # fmt: skip
    """Up to max_attempts model calls. Files from the last attempt stay written in `root`."""
    result = BuildResult(passed=False)
    previous: dict[str, str] | None = None
    feedback: str | None = None
    for number in range(1, max_attempts + 1):
        done = router.call_with_fallback(
            "builder", FALLBACK_ROLE, build_prompt(spec, root, previous, feedback), ref=ref,
            system=BUILD_CODE_SYSTEM,
        )  # fmt: skip
        files, problem = parse_reply(done.text, spec)
        if not problem:
            for rel, body in files.items():
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(body, encoding="utf-8")
            result.written = sorted(files)
            problem = run_checks(spec, root)
            # ruff may have autofixed: remember the file as it is on disk
            files = {rel: (root / rel).read_text(encoding="utf-8") for rel in files}
        result.attempts.append(
            Attempt(
                number, done.cost_usd, done.input_tokens, done.output_tokens, problem, done.model
            )
        )
        if not problem:
            result.passed = True
            break
        previous, feedback = files, problem
    return result


def report(spec: IssueSpec, result: BuildResult, model: str) -> str:
    """Markdown for the PR body: plain facts, including failures and cost."""
    verdict = (
        "ALL CHECKS PASSED" if result.passed else "CHECKS STILL FAILING (draft PR, needs a human)"
    )
    files = ", ".join(f"`{p}`" for p in result.written) or "none"
    fallback = any(a.model and a.model != model for a in result.attempts)
    if fallback:
        counts: dict[str, int] = {}
        for a in result.attempts:
            counts[a.model or model] = counts.get(a.model or model, 0) + 1
        used = ", ".join(f"`{m}` x{n}" for m, n in counts.items())
        who = (
            f"Models used: {used}. **FALLBACK:** the configured builder `{model}` was unavailable "
            "(a temporary server error, still there after the retries), so the fallback model answered."
        )
    else:
        who = f"Model: `{model}`."
    lines = [
        f"**Builder result: {verdict}**",
        "",
        f"{who} Attempts: {len(result.attempts)} of {MAX_ATTEMPTS}. Total cost: ${result.cost_usd}.",
        "",
        f"Files: {files}",
        "",
        "| attempt | model | tokens in/out | cost | result |"
        if fallback
        else "| attempt | tokens in/out | cost | result |",
        "|---|---|---|---|---|" if fallback else "|---|---|---|---|",
    ]
    for a in result.attempts:
        first = a.problem.splitlines()[0] if a.problem else "passed"
        shown = f"{a.model or model} | " if fallback else ""
        lines.append(
            f"| {a.number} | {shown}{a.input_tokens}/{a.output_tokens} | ${a.cost_usd} | {first[:80]} |"
        )
    lines += [
        "",
        (
            "The tests named in the issue, ruff and mypy were run in a clean environment. "
            "The model never had access to tokens or API keys."
        ),
        f"Issue: {spec.title}",
    ]
    return "\n".join(lines) + "\n"
