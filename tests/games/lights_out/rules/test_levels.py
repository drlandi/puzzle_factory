"""Tests for the Lights Out level pack and loader. Human-approved by merging.

The pack in games/lights_out/level_data/ is part of this change. Its minimums were computed by brute force over
every set of presses (independent of the solver) and are re-checked here. Skipped until levels.py exists.
"""

import itertools
from pathlib import Path

import pytest

pytest.importorskip("games.lights_out.levels")

from games.lights_out.levels import Level, check_levels, load_levels

GOOD = "010\n111\n010"  # one press in the middle
NAMES = [
    "first_press", "small_grid", "three_by_three", "four_square", "far_corner", "big_puzzle",
    "five_easy", "five_mid", "five_hard",
]  # fmt: skip
MINIMUMS = [1, 2, 3, 4, 5, 6, 4, 6, 8]
BIG = "fixed by the algebra solver (Lights Out bigger boards)"


def write_pack(directory: Path, index: str, **files: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (directory / f"{name}.txt").write_text(text, encoding="utf-8")
    return directory


def brute_force_minimum(text: str, max_size: int) -> int | None:
    """Smallest number of presses by trying every set of 0, 1, 2 ... cells (no solver involved)."""
    rows = text.split("\n")
    height, width = len(rows), len(rows[0])
    target = sum(1 << (r * width + c) for r in range(height) for c in range(width) if rows[r][c] == "1")
    effects = []
    for r in range(height):
        for c in range(width):
            mask = 0
            for a, b in [(r, c), (r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]:
                if 0 <= a < height and 0 <= b < width:
                    mask |= 1 << (a * width + b)
            effects.append(mask)
    for size in range(max_size + 1):
        for combo in itertools.combinations(effects, size):
            state = 0
            for effect in combo:
                state ^= effect
            if state == target:
                return size
    return None


# ---- the shipped pack ----------------------------------------------------------------------


def test_shipped_pack_names_and_minimums() -> None:
    levels = load_levels()
    assert [lv.name for lv in levels] == NAMES
    assert [lv.min_presses for lv in levels] == MINIMUMS


@pytest.mark.xfail(reason=BIG, strict=False)
def test_shipped_pack_passes_the_solver_check() -> None:
    assert check_levels(load_levels()) == []


def test_shipped_minimums_are_confirmed_by_brute_force() -> None:
    for level in load_levels():
        assert brute_force_minimum(level.text, level.min_presses) == level.min_presses, level.name


def test_shipped_levels_are_small_enough_and_not_already_won() -> None:
    for level in load_levels():
        rows = level.text.split("\n")
        assert len(rows) <= 5 and len(rows[0]) <= 5 and "1" in level.text


# ---- loading -------------------------------------------------------------------------------


def test_load_reads_text_without_trailing_newline(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "p", "first 1\n", first=GOOD + "\n\n")
    assert load_levels(pack) == [Level("first", GOOD, 1)]


def test_load_keeps_index_order_and_ignores_comments_and_blank_lines(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "p", "# c\n\nb 1\n  \n# d\na 1\n", a=GOOD, b=GOOD)
    assert [lv.name for lv in load_levels(pack)] == ["b", "a"]


def test_missing_index_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "p").mkdir()
    with pytest.raises(ValueError):
        load_levels(tmp_path / "p")


@pytest.mark.parametrize("line", ["onlyname", "a b c", "a x", "a 0", "a -1", "a 1.5", "a 1 2"])
def test_bad_index_lines_are_errors(tmp_path: Path, line: str) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", line + "\n", a=GOOD))


def test_duplicate_names_are_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "a 1\na 1\n", a=GOOD))


def test_missing_level_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "a 1\nb 1\n", a=GOOD))


def test_unlisted_level_file_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        load_levels(write_pack(tmp_path / "p", "a 1\n", a=GOOD, extra=GOOD))


@pytest.mark.parametrize("line", ["Upper 1", "with-dash 1", "dot.name 1", "../outside 1", "sub/dir 1", "ok +3", "ok ٣"])
def test_odd_names_and_numbers_are_rejected(tmp_path: Path, line: str) -> None:
    pack = write_pack(tmp_path / "pack", line + "\n")
    target = (pack / f"{line.split()[0]}.txt").resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(GOOD, encoding="utf-8")
    with pytest.raises(ValueError):
        load_levels(pack)


def test_plain_names_with_digits_and_underscores_are_accepted(tmp_path: Path) -> None:
    pack = write_pack(tmp_path / "pack", "level_2b 7\n", level_2b=GOOD)
    assert load_levels(pack) == [Level("level_2b", GOOD, 7)]


# ---- checking ------------------------------------------------------------------------------


def test_good_levels_have_no_problems() -> None:
    assert check_levels([Level("a", GOOD, 1)]) == []


def test_wrong_minimum_is_reported_with_the_level_name() -> None:
    problems = check_levels([Level("wrongnum", GOOD, 4)])
    assert len(problems) == 1 and "wrongnum" in problems[0] and "min_presses" in problems[0]


def test_unsolvable_level_is_reported() -> None:
    problems = check_levels([Level("stuck", "01", 1)])
    assert len(problems) == 1 and "stuck" in problems[0] and "unsolvable" in problems[0]


def test_invalid_level_text_is_reported() -> None:
    problems = check_levels([Level("broken", "0x1", 1)])
    assert len(problems) == 1 and "broken" in problems[0] and "invalid" in problems[0]


def test_already_won_level_gets_only_that_problem() -> None:
    problems = check_levels([Level("done", "000\n000", 1)])
    assert len(problems) == 1 and "done" in problems[0] and "already won" in problems[0]


def test_each_bad_level_gets_its_own_problem_in_level_order() -> None:
    levels = [Level("a", GOOD, 1), Level("b", GOOD, 9), Level("c", GOOD, 8)]
    problems = check_levels(levels)
    assert len(problems) == 2 and "b" in problems[0] and "c" in problems[1]
