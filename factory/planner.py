"""The planner: one sentence in, a validated game plan out (see docs/planner.md).

Steps (each is one model call through the router, so the budget guard and cost log always apply):

  1. spec       sentence -> GAME_SPEC.md and the list of decisions the sentence left open, or a refusal
  2. reference  spec -> a throwaway reference implementation
  3. tests      spec -> oracle, tests and level pack. This call does NOT see the reference, so the tests
                and the reference are two independent readings of the same spec
  4. mutants    spec + reference -> deliberate one-line breakages of the reference
  5. issues     spec -> four builder issues
  then `factory.validate_plan` checks everything without any model. If it fails, one repair call
  (all current files + the failures) is allowed, then the result is reported as it is.

Nothing the model writes is executed in this process: the validator runs it in a subprocess with a
clean environment.
"""

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .builder import ALLOWED_PREFIXES, IssueError, parse_issue
from .errors import FactoryError
from .router import Completion, Router
from .validate_plan import (
    LEVEL_FILE_RE,
    NAME_RE,
    REFERENCE_FILES,
    TEST_FILES,
    Mutant,
    Plan,
    ValidationResult,
    format_mutants,
    load_mutants,
    parse_mutants_text,
    validate,
)

ROOT = Path(__file__).resolve().parents[1]
MODEL_GAME = "sliding_puzzle"  # the validated game used as the format example in the prompts
MAX_SENTENCE_CHARS = 600
MAX_REPAIR_ROUNDS = 3
BLOCK_RE = re.compile(
    r"^=== FILE: (\S+) ===\n(.*?)\n=== END FILE ===[ \t]*$", re.DOTALL | re.MULTILINE
)
SPEC_PATH_RE = re.compile(r"games/([a-z][a-z0-9_]{1,30})/GAME_SPEC\.md")
ISSUE_FILES = (
    "issues/01_rules.md",
    "issues/02_solver.md",
    "issues/03_levels.md",
    "issues/04_session.md",
)

FORMAT_NOTE = (
    "\n\nIMPORTANT: your previous reply to this request could not be read, because it was not in the "
    "required format. Reply again with the complete answer. Put every `=== FILE: path ===` marker, every "
    "`=== END FILE ===` marker and every single line of every file on its own line, using normal line "
    "breaks. Never join lines with spaces."
)

PLANNER_SYSTEM = (
    "You are a meticulous software designer and test author. You follow the requested output format "
    "exactly. You never write anything outside the requested file blocks. Every file is written with normal "
    "line breaks, one line of text or code per line, never joined into one long line."
)


class PlannerError(FactoryError):
    """The planner could not produce a plan (bad model output, name clash). The reason is in the text."""


@dataclass
class PlanRun:
    sentence: str
    refused: str = ""
    name: str = ""
    decisions: str = ""
    plan: Plan | None = None
    issues: dict[str, str] = field(default_factory=dict)
    issue_problems: list[str] = field(default_factory=list)
    validation: ValidationResult | None = None
    completions: list[Completion] = field(default_factory=list)
    repair_rounds: int = 0
    format_retries: int = 0  # times a step reply could not be read and was asked for again

    @property
    def cost(self) -> Decimal:
        return sum((c.cost_usd for c in self.completions), Decimal(0))

    @property
    def ok(self) -> bool:
        return (
            bool(self.plan)
            and bool(self.validation and self.validation.passed)
            and not self.issue_problems
        )


def parse_blocks(text: str) -> dict[str, str]:
    """`=== FILE: path ===` blocks. Later blocks with the same path replace earlier ones."""
    return {path: body.rstrip("\n") + "\n" for path, body in BLOCK_RE.findall(text)}


def render_prompt(template: str, values: dict[str, str]) -> str:
    """Single-pass substitution of {name} (the substituted text is never scanned again)."""
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def read_prompt(name: str, root: Path) -> str:
    return (root / "prompts" / name).read_text(encoding="utf-8")


def model_files(root: Path, pattern_dir: str, names: tuple[str, ...]) -> str:
    return "\n".join(
        f"--- {name} ---\n{(root / pattern_dir / name).read_text(encoding='utf-8')}"
        for name in names
    )


def ask(router: Router, run: PlanRun, prompt: str, *, ref: str) -> str:
    done = router.call("planner", prompt, ref=ref, system=PLANNER_SYSTEM)
    run.completions.append(done)
    if not done.text.strip():
        raise PlannerError(
            "the planner model returned no text; it most likely spent its whole output limit "
            f"({done.output_tokens} tokens) on hidden reasoning. Raise `max_output_tokens` of role "
            "`planner` in config/roles.toml."
        )
    return done.text


def excerpt(text: str, head: int = 700, tail: int = 300) -> str:
    """The start and the end of a model reply, for error messages (the full reply is not logged)."""
    facts = (
        f"{len(text)} characters, {text.count(chr(10))} line breaks, {text.count(chr(13))} carriage returns; "
        f"starts with {text[:100]!r}\n"
    )
    if len(text) <= head + tail:
        return facts + text
    return f"{facts}{text[:head]}\n[... {len(text) - head - tail} characters left out ...]\n{text[-tail:]}"


def need(blocks: dict[str, str], paths: list[str], step: str, text: str = "") -> None:
    missing = [p for p in paths if p not in blocks]
    if missing:
        raise PlannerError(
            f"the {step} step did not return these files: {', '.join(missing)}\n"
            f"files it did return: {', '.join(blocks) or 'none'}\n--- reply excerpt ---\n{excerpt(text)}"
        )


def ask_files(
    router: Router, run: PlanRun, prompt: str, *, ref: str, paths: list[str], step: str
) -> dict[str, str]:
    """Ask for file blocks. If a file is missing, ask once more with FORMAT_NOTE (counted in the run)."""
    for attempt in (1, 2):
        text = ask(router, run, prompt + (FORMAT_NOTE if attempt == 2 else ""), ref=ref)
        blocks = parse_blocks(text)
        if all(path in blocks for path in paths):
            return blocks
        if attempt == 1:
            run.format_retries += 1
    need(blocks, paths, step, text)
    raise AssertionError("need() raises when a path is missing")  # pragma: no cover


def check_issues(issues: dict[str, str], plan: Plan, root: Path) -> list[str]:
    """Each issue must parse in the builder's format and point at files that exist or will exist."""
    problems: list[str] = []
    game_prefix = f"games/{plan.name}/"
    for path in ISSUE_FILES:
        try:
            spec = parse_issue(issues[path])
        except IssueError as error:
            problems.append(f"{path}: {error}")
            continue
        for written in spec.write_files:
            if not written.startswith(game_prefix) or not written.startswith(ALLOWED_PREFIXES):
                problems.append(f"{path}: file to write outside {game_prefix}: {written}")
        for context in spec.context_files:
            if not context.startswith(game_prefix) and not (root / context).exists():
                problems.append(f"{path}: context file does not exist: {context}")
        for test in spec.test_files:
            name = test.rsplit("/", 1)[-1]
            if test != f"tests/games/{plan.name}/rules/{name}" or name not in plan.tests:
                problems.append(f"{path}: test file is not part of the plan: {test}")
    return problems


def plan_files(plan: Plan, issues: dict[str, str] | None = None) -> str:
    """All current files as one text, for the repair prompt."""
    parts = [f"--- games/{plan.name}/GAME_SPEC.md ---\n{plan.spec}"]
    parts += [f"--- levels/{n} ---\n{t}" for n, t in plan.level_files.items()]
    parts += [f"--- tests/{n} ---\n{t}" for n, t in plan.tests.items()]
    parts += [f"--- reference/{n} ---\n{t}" for n, t in plan.reference.items()]
    parts.append("--- mutants.txt ---\n" + format_mutants(plan.mutants))
    return "\n".join(parts)


def apply_repair(plan: Plan, blocks: dict[str, str]) -> None:
    for path, body in blocks.items():
        if path == f"games/{plan.name}/GAME_SPEC.md":
            plan.spec = body
        elif path == "mutants.txt":
            plan.mutants = parse_mutants_text(body)
        elif path == "mutants.json":
            plan.mutants = load_mutants(body)
        elif path.startswith("reference/") and path.removeprefix("reference/") in REFERENCE_FILES:
            plan.reference[path.removeprefix("reference/")] = body
        elif path.startswith("tests/") and path.removeprefix("tests/") in TEST_FILES:
            plan.tests[path.removeprefix("tests/")] = body
        elif path.startswith("levels/") and LEVEL_FILE_RE.fullmatch(path.removeprefix("levels/")):
            plan.level_files[path.removeprefix("levels/")] = body


def run_plan(
    router: Router, sentence: str, root: Path, *, ref: str, repair_rounds: int = MAX_REPAIR_ROUNDS
) -> PlanRun:
    sentence = " ".join(sentence.split())
    if not sentence or len(sentence) > MAX_SENTENCE_CHARS:
        raise PlannerError(
            f"the request must be one sentence of 1 to {MAX_SENTENCE_CHARS} characters"
        )
    run = PlanRun(sentence=sentence)
    example_spec = (root / "games" / MODEL_GAME / "GAME_SPEC.md").read_text(encoding="utf-8")
    engine_base = (root / "engine" / "base.py").read_text(encoding="utf-8")
    engine_search = (root / "engine" / "search.py").read_text(encoding="utf-8")

    # 1. spec (or refusal); one more try if the reply cannot be read
    spec_prompt = render_prompt(
        read_prompt("planner_spec.txt", root),
        {"example_spec": example_spec, "engine_base": engine_base, "sentence": sentence},
    )
    for attempt in (1, 2):
        text = ask(router, run, spec_prompt + (FORMAT_NOTE if attempt == 2 else ""), ref=ref)
        if text.lstrip().startswith("REFUSE:"):
            run.refused = text.strip().removeprefix("REFUSE:").strip()
            return run
        blocks = parse_blocks(text)
        spec_paths = [p for p in blocks if SPEC_PATH_RE.fullmatch(p)]
        if len(spec_paths) == 1 and "decisions.md" in blocks:
            break
        if attempt == 2:
            raise PlannerError(
                "the spec step must return one games/<name>/GAME_SPEC.md and decisions.md "
                "(asked twice)\n"
                f"files it did return: {', '.join(blocks) or 'none'}\n"
                f"--- reply excerpt ---\n{excerpt(text)}"
            )
        run.format_retries += 1
    match = SPEC_PATH_RE.fullmatch(spec_paths[0])
    assert match is not None
    name = match.group(1)
    if (
        not NAME_RE.fullmatch(name)
        or (root / "games" / name).exists()
        or (root / "tests/games" / name).exists()
    ):
        raise PlannerError(f"the game name {name!r} is invalid or already used")
    spec = blocks[spec_paths[0]]
    run.name, run.decisions = name, blocks["decisions.md"]

    # 2. reference
    blocks = ask_files(
        router,
        run,
        render_prompt(
            read_prompt("planner_reference.txt", root),
            {
                "game_name": name,
                "spec": spec,
                "engine_base": engine_base,
                "engine_search": engine_search,
                "example_code": model_files(root, f"games/{MODEL_GAME}", REFERENCE_FILES),
            },
        ),
        ref=ref,
        paths=[f"reference/{n}" for n in REFERENCE_FILES],
        step="reference",
    )
    reference = {n: blocks[f"reference/{n}"] for n in REFERENCE_FILES}

    # 3. tests and levels (the reference is NOT shown)
    blocks = ask_files(
        router,
        run,
        render_prompt(
            read_prompt("planner_tests.txt", root),
            {
                "game_name": name,
                "spec": spec,
                "example_tests": model_files(root, f"tests/games/{MODEL_GAME}/rules", TEST_FILES),
            },
        ),
        ref=ref,
        paths=[f"tests/{n}" for n in TEST_FILES] + ["levels/index.txt"],
        step="tests",
    )
    tests = {n: blocks[f"tests/{n}"] for n in TEST_FILES}
    levels = {p.removeprefix("levels/"): b for p, b in blocks.items() if p.startswith("levels/")}
    bad_names = [n for n in levels if not LEVEL_FILE_RE.fullmatch(n)]
    if bad_names:
        raise PlannerError(f"the tests step returned level files with unsafe names: {bad_names}")

    # 4. mutants
    blocks = ask_files(
        router,
        run,
        render_prompt(
            read_prompt("planner_mutants.txt", root),
            {
                "game_name": name,
                "spec": spec,
                "reference": "\n".join(f"--- {n} ---\n{t}" for n, t in reference.items()),
            },
        ),
        ref=ref,
        paths=["mutants.txt"],
        step="mutants",
    )
    try:
        mutants: list[Mutant] = parse_mutants_text(blocks["mutants.txt"])
    except ValueError as error:
        raise PlannerError(f"the mutants step returned unusable text: {error}") from error

    plan = Plan(
        name=name, spec=spec, level_files=levels, tests=tests, reference=reference, mutants=mutants
    )
    run.plan = plan

    # 5. issues
    blocks = ask_files(
        router,
        run,
        render_prompt(
            read_prompt("planner_issues.txt", root),
            {
                "example_issues": read_prompt("planner_issue_examples.txt", root),
                "game_name": name,
                "spec": spec,
            },
        ),
        ref=ref,
        paths=list(ISSUE_FILES),
        step="issues",
    )
    run.issues = {p: blocks[p] for p in ISSUE_FILES}

    # validation, with at most `repair_rounds` repair calls
    run.validation = validate(plan, root)
    run.issue_problems = check_issues(run.issues, plan, root)
    while not run.ok and run.repair_rounds < repair_rounds:
        run.repair_rounds += 1
        failures = (run.validation.failures() if run.validation else "") + "\n".join(
            run.issue_problems
        )
        text = ask(
            router,
            run,
            render_prompt(
                read_prompt("planner_repair.txt", root),
                {"failures": failures, "files": plan_files(plan)},
            ),
            ref=ref,
        )
        blocks = parse_blocks(text)
        try:
            apply_repair(plan, blocks)
        except (ValueError, KeyError, TypeError) as error:
            raise PlannerError(f"the repair step returned unusable output: {error}") from error
        for path in ISSUE_FILES:
            if path in blocks:
                run.issues[path] = blocks[path]
        run.validation = validate(plan, root)
        run.issue_problems = check_issues(run.issues, plan, root)
    return run


def write_plan(run: PlanRun, root: Path) -> list[str]:
    """Write the plan into the working tree. Returns the paths written (relative to `root`)."""
    plan = run.plan
    if plan is None:
        return []
    written: list[str] = []

    def put(rel: str, text: str) -> None:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(rel)

    put(f"games/{plan.name}/GAME_SPEC.md", plan.spec)
    for name, text in plan.level_files.items():
        put(f"games/{plan.name}/level_data/{name}", text)
    for package in (f"tests/games/{plan.name}", f"tests/games/{plan.name}/rules"):
        put(f"{package}/__init__.py", "")
    for name, text in plan.tests.items():
        put(f"tests/games/{plan.name}/rules/{name}", text)
    base = f"planner_runs/{plan.name}"
    put(f"{base}/sentence.txt", run.sentence + "\n")
    put(f"{base}/decisions.md", run.decisions)
    for name, text in plan.reference.items():
        put(f"{base}/reference/{name}.txt", text)  # .txt: kept out of ruff and mypy on purpose
    put(f"{base}/mutants.json", json.dumps([m.__dict__ for m in plan.mutants], indent=1) + "\n")
    for path, text in run.issues.items():
        put(f"{base}/{path}", text)
    if run.validation:
        put(f"{base}/validation_report.md", run.validation.to_markdown())
    return written


def summary(run: PlanRun, model: str) -> str:
    """The pull request body, or the comment when the planner refused."""
    lines = [f"**Planner result for:** {run.sentence}", ""]
    if run.refused:
        return (
            "\n".join(
                lines + ["**The planner refused:** " + run.refused, "", cost_line(run, model)]
            )
            + "\n"
        )
    lines.append(
        f"Game name chosen: `{run.name}`. Model: `{model}`. Repair rounds used: {run.repair_rounds}. "
        f"Format retries (a reply could not be read and was asked for again): {run.format_retries}."
    )
    verdict = "VALIDATION PASSED" if run.ok else "VALIDATION FAILED (draft: needs a human)"
    lines += ["", f"## {verdict}", ""]
    if run.validation:
        lines.append(run.validation.to_markdown().split("\n", 2)[2])
    if run.issue_problems:
        lines += ["Builder issue problems:", *[f"- {p}" for p in run.issue_problems], ""]
    lines += ["## Decisions the sentence left open (read these)", "", run.decisions, ""]
    lines += [cost_line(run, model), ""]
    lines += [
        "## What to do",
        "1. Read the decisions above and the spec. Disagree with a decision? Say so in a comment; do not merge.",
        "2. Wait for the green checks, then merge. The tests skip until the game code exists.",
        (
            f"3. Create the four builder issues from `planner_runs/{run.name}/issues/` in order, "
            "label each `approved` after the previous one is merged."
        ),
    ]
    return "\n".join(lines) + "\n"


def cost_line(run: PlanRun, model: str) -> str:
    tokens_in = sum(c.input_tokens for c in run.completions)
    tokens_out = sum(c.output_tokens for c in run.completions)
    return (
        f"_planner: {len(run.completions)} calls, model `{model}`, {tokens_in} in / {tokens_out} out tokens, "
        f"cost ${run.cost}._"
    )
