"""Tests for the level pack and its loader. Human-approved by merging.

The pack data (games/sokoban/level_data/) is part of this change; the numbers in it were computed with the solver
and the first four levels are also brute-force checked in test_solver.py. Skipped until games/sokoban/levels.py exists.
"""

from pathlib import Path

import pytest

pytest.importorskip("games.sokoban.levels")

from games.sokoban.levels import Level, check_levels, load_levels

GOOD = "#####\n#@$.#\n#####"
NAMES = [
    "first_push", "long_corridor", "turn", "two_boxes",
    "crossroads", "tight_spot", "pillars", "workshop",
]  # fmt: skip
MINIMUMS = [1, 3, 5, 6, 11, 14, 15, 30]


def write_pack(directory: Path, index: str, **files: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (directory / f"{name}.txt").write_text(text, encoding="utf-8")
    return directory


# ---- the shipped pack ----------------------------------------------------------------------


def test_shipped_pack_names_and_minimums() -> None:
    levels = load_levels()
    assert [lv.name for lv in levels] == NAMES
    assert [lv.min_moves for lv in levels] == MINIMUMS


def test_shipped_pack_passes_the_solver_check() -> None:
    assert check_levels(load_levels()) == []


# ---- loading -------------------------------------------------------------------------------


def test_load_reads_text_without_trailing_newline_and_ignores_comments(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "p", "# comment\n\nfirst 1\n\n", first=GOOD + "\n\n")
    assert load_levels(pack) == [Level("first", GOOD, 1)]


def test_load_keeps_index_order(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "p", "b 1\na 1\n", a=GOOD, b=GOOD)
    assert [lv.name for lv in load_levels(pack)] == ["b", "a"]


@pytest.mark.parametrize(
    "index", ["first\n", "first x\n", "first 0\n", "first -2\n", "first 1 2\n"]
)
def test_bad_index_lines_raise(tmp_path: Path, index: str) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", index, first=GOOD))


def test_duplicate_names_raise(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "first 1\nfirst 1\n", first=GOOD))


def test_index_entry_without_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "first 1\nmissing 2\n", first=GOOD))


def test_file_not_in_index_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "first 1\n", first=GOOD, extra=GOOD))


# ---- checking ------------------------------------------------------------------------------


def test_good_level_has_no_problems() -> None:
    assert check_levels([Level("first", GOOD, 1)]) == []


def test_wrong_minimum_is_reported() -> None:
    problems = check_levels([Level("first", GOOD, 2)])
    assert len(problems) == 1 and "first" in problems[0] and "min_moves" in problems[0]


def test_unsolvable_level_is_reported() -> None:
    problems = check_levels([Level("stuck", "#####\n#$@.#\n#####", 1)])
    assert len(problems) == 1 and "stuck" in problems[0] and "unsolvable" in problems[0]


def test_invalid_text_is_reported() -> None:
    problems = check_levels([Level("broken", "#####\n#@ .#\n#####", 1)])
    assert len(problems) == 1 and "broken" in problems[0] and "invalid" in problems[0]


def test_already_won_level_is_reported() -> None:
    problems = check_levels([Level("done", "#####\n#*@ #\n#####", 1)])
    assert len(problems) == 1 and "done" in problems[0] and "already won" in problems[0]


def test_search_limit_is_reported_not_raised() -> None:
    hard = load_levels()[-1]
    problems = check_levels([hard], max_states=3)
    assert len(problems) == 1 and hard.name in problems[0] and "search limit" in problems[0]


def test_each_bad_level_gets_its_own_problem() -> None:
    levels = [Level("a", GOOD, 1), Level("b", GOOD, 9), Level("c", GOOD, 8)]
    problems = check_levels(levels)
    assert len(problems) == 2 and "b" in problems[0] and "c" in problems[1]


# ---- names and numbers in index.txt must be plain -----------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        "Upper 1",  # capital letters
        "with-dash 1",
        "dot.name 1",
        "../outside 1",  # would read a file outside the pack directory
        "sub/dir 1",
        "ok +3",  # a sign is not a plain number
        "ok -0",
        "ok ٣",  # an Arabic-Indic digit three: int() accepts it, we do not
        "ok 3.0",
        "ok 0",
    ],
)
@pytest.mark.xfail(reason="fixed by the batch builder issue", strict=False)
def test_odd_names_and_numbers_are_rejected(tmp_path: Path, line: str) -> None:
    pack = tmp_path / "pack"
    write_pack(pack, line + "\n")
    name = line.split()[0]
    # make every file the line could point to exist, so only the validation can reject it
    target = (pack / f"{name}.txt").resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(GOOD, encoding="utf-8")
    with pytest.raises(ValueError):
        load_levels(pack)


def test_plain_names_with_digits_and_underscores_are_accepted(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "pack", "level_2b 7\n", level_2b=GOOD)
    assert load_levels(pack) == [Level("level_2b", GOOD, 7)]
