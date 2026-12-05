"""Extra context for the reviewer, read from the pull request checkout as DATA (never executed).

The reviewer used to see only the diff, so it complained about tests it could not see and about files
it could not read (builder runs 1 to 3: most findings were such context gaps). This adds:
  * the list of files in the repo,
  * every GAME_SPEC.md (the rules),
  * the full current text of each changed Python file outside tests/,
  * tests whose file name contains the stem of a changed module (test_rules.py for rules.py).

    python -m factory.review_context --repo pr --base <sha> --head <sha>
"""

import argparse
import subprocess
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

MAX_FILE_CHARS = 12_000
MAX_TOTAL_CHARS = 30_000


def read_capped(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if len(text) > MAX_FILE_CHARS:
        return text[:MAX_FILE_CHARS] + "\n[file truncated]\n"
    return text


def related_tests(files: Sequence[str], changed: Sequence[str]) -> list[str]:
    """Test files whose name contains the stem of a changed non-test module."""
    stems = {PurePosixPath(p).stem for p in changed if p.endswith(".py") and not p.startswith("tests/")}
    stems.discard("__init__")
    found = [
        f for f in files
        if f.startswith("tests/") and f.endswith(".py")
        and any(stem in PurePosixPath(f).stem for stem in stems)
    ]  # fmt: skip
    return sorted(found)


def build_context(repo: Path, files: Sequence[str], changed: Sequence[str]) -> str:
    """Plain-text context block. `files` are all tracked files, `changed` those the diff touches."""
    parts = ["## CONTEXT (read-only; the diff above is what is being reviewed)\n"]
    parts.append("### Files in the repository\n" + "\n".join(files) + "\n")
    wanted: list[str] = [f for f in files if f.endswith("GAME_SPEC.md")]
    wanted += [p for p in changed if p.endswith(".py") and not p.startswith("tests/") and p in files]
    wanted += related_tests(files, changed)
    seen: set[str] = set()
    total = sum(len(p) for p in parts)
    for rel in wanted:
        if rel in seen or not (repo / rel).is_file():
            continue
        seen.add(rel)
        block = f"\n### {rel}\n```\n{read_capped(repo / rel)}```\n"
        if total + len(block) > MAX_TOTAL_CHARS:
            parts.append(f"\n### {rel}\n[omitted: context size limit reached]\n")
            continue
        parts.append(block)
        total += len(block)
    return "".join(parts)


def git_lines(repo: Path, *args: str) -> list[str]:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return [line for line in done.stdout.splitlines() if line]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory.review_context")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args(argv)
    changed = git_lines(args.repo, "diff", "--name-only", f"{args.base}...{args.head}")
    files = git_lines(args.repo, "ls-files")
    print(build_context(args.repo, files, changed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
