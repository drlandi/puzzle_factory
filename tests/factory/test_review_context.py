import subprocess
from pathlib import Path

from factory.review_context import (
    MAX_FILE_CHARS,
    MAX_TOTAL_CHARS,
    build_context,
    main,
    related_tests,
)

FILES = [
    "engine/search.py",
    "games/sokoban/GAME_SPEC.md",
    "games/sokoban/rules.py",
    "tests/engine/test_search.py",
    "tests/games/sokoban/rules/test_rules.py",
    "tests/games/sokoban/rules/test_solver.py",
]


def make_repo(tmp_path: Path) -> Path:
    for rel in FILES:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"content of {rel}\n", encoding="utf-8")
    return tmp_path


def test_related_tests_match_by_module_stem() -> None:
    assert related_tests(FILES, ["engine/search.py"]) == ["tests/engine/test_search.py"]
    assert related_tests(FILES, ["games/sokoban/solver.py"]) == [
        "tests/games/sokoban/rules/test_solver.py"
    ]
    assert related_tests(FILES, ["README.md", "tests/engine/test_search.py"]) == []


def test_context_has_file_list_spec_changed_file_and_related_test(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    text = build_context(repo, FILES, ["games/sokoban/rules.py"])
    assert "### Files in the repository" in text and "engine/search.py" in text
    assert "content of games/sokoban/GAME_SPEC.md" in text
    assert "content of games/sokoban/rules.py" in text
    assert "content of tests/games/sokoban/rules/test_rules.py" in text


def test_unrelated_files_are_not_included(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    text = build_context(repo, FILES, ["games/sokoban/rules.py"])
    assert "content of tests/engine/test_search.py" not in text


def test_big_files_are_truncated_and_total_is_capped(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "games/sokoban/rules.py").write_text("x" * (MAX_FILE_CHARS * 5), encoding="utf-8")
    for rel in ("games/sokoban/GAME_SPEC.md", "tests/games/sokoban/rules/test_rules.py"):
        (repo / rel).write_text("y" * MAX_FILE_CHARS, encoding="utf-8")
    text = build_context(repo, FILES, ["games/sokoban/rules.py"])
    assert "[file truncated]" in text
    assert len(text) <= MAX_TOTAL_CHARS + 2_000
    assert "omitted: context size limit" in text


def test_missing_files_are_skipped(tmp_path: Path) -> None:
    text = build_context(tmp_path, FILES, ["games/sokoban/rules.py"])
    assert "### Files in the repository" in text


def test_main_reads_git_diff_and_prints_context(tmp_path: Path, capsys: object) -> None:
    repo = make_repo(tmp_path)

    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    (repo / "games/sokoban/rules.py").write_text("changed\n", encoding="utf-8")
    git("commit", "-q", "-am", "change")
    head = git("rev-parse", "HEAD")
    assert main(["--repo", str(repo), "--base", base, "--head", head]) == 0
    out = capsys.readouterr().out  # type: ignore[attr-defined]
    assert "changed" in out and "test_rules.py" in out
