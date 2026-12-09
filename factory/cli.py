"""Command line entry point used by the GitHub Actions workflows.

    python -m factory.cli review --ref pr-12 --input diff.txt --output review.md --cost-log costs.csv
    python -m factory.cli build  --ref issue-7 --input issue.md --output build.md --cost-log costs.csv
    python -m factory.cli code   --ref issue-7 --input issue.md --output pr_body.md --cost-log costs.csv
    python -m factory.cli plan   --ref plan-1 --input sentence.txt --output summary.md --cost-log costs.csv
    python -m factory.cli smoke  --ref smoke --output smoke.md --cost-log costs.csv --config config/smoke.toml \
        --role smoke_anthropic

`smoke` makes one tiny call (a few dozen tokens) to the role given by --role (default "smoke") to prove that a real provider,
its price entry and the cost log work together. It needs no --input.

Both commands read a text file, make exactly one model call through the router (so the budget
guard and the cost log always apply), and write a markdown comment to --output.
Exit codes: 0 ok, 2 configuration or provider problem, 3 refused by a budget or run limit.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .builder import FALLBACK_ROLE, IssueError, parse_issue, report, run_build
from .errors import BudgetExceededError, FactoryError, RunLimitExceededError
from .planner import PlannerError, run_plan, summary, write_plan
from .router import Completion, Router, build_router

ROOT = Path(__file__).resolve().parents[1]
MAX_INPUT_CHARS = 60_000  # about 20K tokens: caps what one call can cost

REVIEW_SYSTEM = (
    "You are a strict code reviewer for a small Python project. You get a DIFF and a CONTEXT block "
    "(file list, game specs, full changed files, related tests). Reply with a one-line verdict "
    "(APPROVE or REQUEST CHANGES), then at most 6 concrete problems, most serious first, each naming "
    "the file and function. Rules: judge correctness against the spec first, style last. Report only "
    "problems you can point to in the code you were shown. If the context lists tests for a module, "
    "do not say tests are missing. Do not guess about files you cannot see; put anything unverifiable "
    "in ONE final line starting 'Unverified:'. Do not praise."
)
BUILD_SYSTEM = (
    "You are a software engineer. Read the issue and reply with a short implementation plan: "
    "files to change, tests to add, risks. Do not write code yet."
)

SMOKE_PROMPT = "Reply with the single word OK."

EXIT_OK = 0
EXIT_ERROR = 2
EXIT_REFUSED = 3
EXIT_CHECKS_FAILED = 1
EXIT_PLAN_REFUSED = 4
DEFAULT_ROLES = {"smoke": "smoke", "review": "reviewer", "build": "builder"}


def read_limited(path: Path) -> str:
    """Read a text file, cutting it at MAX_INPUT_CHARS and saying so."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) <= MAX_INPUT_CHARS:
        return text
    return text[:MAX_INPUT_CHARS] + "\n\n[input truncated by the factory to limit cost]\n"


def footer(done: Completion) -> str:
    """The honest cost line appended to every comment the factory posts."""
    return (
        f"\n\n---\n_factory call: role `{done.role}`, model `{done.model}`, "
        f"{done.input_tokens} in / {done.output_tokens} out tokens, "
        f"cost ${done.cost_usd}, month total ${done.month_total_usd}"
        f"{' (BUDGET WARNING)' if done.budget_warning else ''}._"
    )


def run_command(
    router: Router, command: str, *, ref: str, text: str, role: str, system: str | None = None
) -> Completion:
    """One model call: `review` -> reviewer role, `build` -> builder role, `smoke` -> smoke role.

    `role` is always given (default per command: see DEFAULT_ROLES). `system` replaces the built-in
    review prompt, used for reviews that are not of a diff (for example a spec review).
    """
    if command == "smoke":
        return router.call(role, SMOKE_PROMPT, ref=ref)
    if command == "review":
        prefix = "Review this diff:\n\n" if system is None else "Material to review:\n\n"
        return router.call(role, prefix + text, ref=ref, system=system or REVIEW_SYSTEM)
    return router.call(role, "Issue:\n\n" + text, ref=ref, system=BUILD_SYSTEM)


def run_code_command(args: argparse.Namespace, router: Router | None) -> int:
    """`code`: build files for an approved issue. Exit 0 all checks passed, 1 checks failed."""
    try:
        spec = parse_issue(args.input.read_text(encoding="utf-8", errors="replace"))
        active = router or build_router(
            args.config,
            args.prices,
            args.cost_log,
            only_role="builder",
            optional_roles=(FALLBACK_ROLE,),
        )
        model = active.model_of("builder")
        result = run_build(active, spec, args.repo, ref=args.ref)
    except (BudgetExceededError, RunLimitExceededError) as error:
        args.output.write_text(
            f"**The factory refused to call a model:** {error}\n\nNo money was spent.\n",
            encoding="utf-8",
        )
        return EXIT_REFUSED
    except (FactoryError, IssueError, OSError) as error:
        args.output.write_text(f"**The factory failed:** {error}\n", encoding="utf-8")
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    args.output.write_text(report(spec, result, model), encoding="utf-8")
    return EXIT_OK if result.passed else EXIT_CHECKS_FAILED


def run_plan_command(args: argparse.Namespace, router: Router | None) -> int:
    """`plan`: one sentence in --input, a validated game plan written into --repo.

    Exit 0 plan validated, 1 plan written but validation failed, 4 the planner refused the request.
    """
    try:
        sentence = args.input.read_text(encoding="utf-8", errors="replace")
        active = router or build_router(
            args.config, args.prices, args.cost_log, only_role="planner"
        )
        model = active.model_of("planner")
        result = run_plan(active, sentence, args.repo, ref=args.ref)
    except (BudgetExceededError, RunLimitExceededError) as error:
        args.output.write_text(
            f"**The factory refused to call a model:** {error}\n\nNo money was spent on this step.\n",
            encoding="utf-8",
        )
        return EXIT_REFUSED
    except (FactoryError, PlannerError, OSError) as error:
        args.output.write_text(f"**The planner failed:** {error}\n", encoding="utf-8")
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR
    if result.refused:
        args.output.write_text(summary(result, model), encoding="utf-8")
        return EXIT_PLAN_REFUSED
    write_plan(result, args.repo)
    args.output.write_text(summary(result, model), encoding="utf-8")
    return EXIT_OK if result.ok else EXIT_CHECKS_FAILED


def main(argv: Sequence[str] | None = None, router: Router | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory.cli")
    parser.add_argument("command", choices=["review", "build", "code", "plan", "smoke"])
    parser.add_argument("--ref", required=True, help="e.g. pr-12 or issue-7 (goes in the cost log)")
    parser.add_argument("--input", type=Path, help="required for review and build")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cost-log", required=True, type=Path)
    parser.add_argument(
        "--repo", type=Path, default=ROOT, help="code and plan only: working tree to write into"
    )
    parser.add_argument(
        "--role", help="role to call (default: smoke, reviewer or builder by command)"
    )
    parser.add_argument(
        "--system-file", type=Path, help="review only: use this text as the system prompt"
    )
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "roles.toml")
    parser.add_argument("--prices", type=Path, default=ROOT / "config" / "prices.toml")
    args = parser.parse_args(argv)
    if args.command != "smoke" and args.input is None:
        parser.error(f"--input is required for {args.command}")

    if args.command == "code":
        return run_code_command(args, router)
    if args.command == "plan":
        return run_plan_command(args, router)
    role = args.role or DEFAULT_ROLES[args.command]

    try:
        active = router or build_router(
            args.config,
            args.prices,
            args.cost_log,
            only_role=role,
        )
        system = args.system_file.read_text(encoding="utf-8") if args.system_file else None
        text = "" if args.command == "smoke" else read_limited(args.input)
        done = run_command(active, args.command, ref=args.ref, text=text, role=role, system=system)
    except (BudgetExceededError, RunLimitExceededError) as error:
        args.output.write_text(
            f"**The factory refused to call a model:** {error}\n\nNo money was spent.\n",
            encoding="utf-8",
        )
        print(f"refused: {error}", file=sys.stderr)
        return EXIT_REFUSED
    except (FactoryError, OSError) as error:
        args.output.write_text(f"**The factory failed:** {error}\n", encoding="utf-8")
        print(f"error: {error}", file=sys.stderr)
        return EXIT_ERROR

    if not done.text.strip():
        args.output.write_text(
            "**The model returned no text.** It most likely used its whole output limit "
            f"({done.output_tokens} tokens) on hidden reasoning. Raise `max_output_tokens` of role "
            f"`{done.role}` in config/roles.toml. The call was still paid for." + footer(done),
            encoding="utf-8",
        )
        print("error: the model returned no text", file=sys.stderr)
        return EXIT_ERROR

    args.output.write_text(done.text.strip() + footer(done), encoding="utf-8")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
