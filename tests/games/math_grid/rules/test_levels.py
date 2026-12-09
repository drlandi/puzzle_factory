"""Tests for the math grid level loader and level checker. Skipped until levels.py exists."""

from pathlib import Path

import pytest

pytest.importorskip("games.math_grid.levels")

from games.math_grid.levels import Level, check_levels, load_levels
from tests.games.math_grid.rules.oracle import minimum_moves

GOOD = "1 2 3 4\n1 2 3 6\n1 2 3 6\n1 2 3 6"
GOOD2 = "1 2 3 4\n1 2 4 -2\n1 2 3 7\n4 3 2 -2"


def make_pack(tmp_path: Path, index: str, files: dict[str, str]) -> Path:
    (tmp_path / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (tmp_path / f"{name}.txt").write_text(text, encoding="utf-8")
    return tmp_path


def test_shipped_pack_loads_and_is_proven() -> None:
    levels = load_levels()
    assert len(levels) == 6
    assert [level.name for level in levels] == [
        "first",
        "second",
        "third",
        "fourth",
        "fifth",
        "sixth",
    ]
    assert check_levels(levels) == []


def test_shipped_minimums_match_the_independent_oracle() -> None:
    for level in load_levels():
        assert level.min_moves == 6, level.name
        assert minimum_moves(level.text) == level.min_moves, level.name


def test_shipped_levels_are_distinct_and_valid() -> None:
    levels = load_levels()
    texts = [level.text for level in levels]
    assert len(set(texts)) == len(texts)
    for level in levels:
        assert len(level.text.split("\n")) == 4
        assert not level.text.endswith("\n")


def test_loading_order_text_and_trailing_newline(tmp_path: Path) -> None:
    pack = make_pack(
        tmp_path,
        "# comment\n\nb 6\na 6\n",
        {"a": GOOD + "\n", "b": GOOD2 + "\n\n"},
    )
    levels = load_levels(pack)
    assert levels == [Level("b", GOOD2, 6), Level("a", GOOD, 6)]


@pytest.mark.parametrize(
    "index",
    [
        "a",
        "a 6 7",
        "a six",
        "a -6",
        "a 0",
        "a +6",
        "a ٦",
        "A 6",
        "a-b 6",
        "a.b 6",
        "a 6\na 6",
        "ü 6",
        "a 6.5",
        "a  6x",
    ],
)
def test_bad_index_lines_are_rejected(tmp_path: Path, index: str) -> None:
    pack = make_pack(tmp_path, index + "\n", {index.split()[0]: GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_name_characters_allowed(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "level_2 6\n", {"level_2": GOOD})
    assert load_levels(pack)[0].name == "level_2"


def test_missing_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 6\nb 6\n", {"a": GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_unlisted_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 6\n", {"a": GOOD, "b": GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_check_levels_accepts_good_levels() -> None:
    assert check_levels([Level("ok", GOOD, 6), Level("two", GOOD2, 6)]) == []


def test_check_levels_reports_each_problem_with_the_name() -> None:
    levels = [
        Level("fine", GOOD, 6),
        Level("broken", "1 2 3 4\n1 1 3 5\n1 2 3 5\n1 2 3 5", 6),
        Level("stuck", "1 2 3 4\n1 2 3 99\n1 2 3 6\n1 2 3 6", 6),
        Level("wrong", GOOD, 5),
    ]
    problems = check_levels(levels)
    assert len(problems) == 3
    assert "broken" in problems[0] and "invalid" in problems[0]
    assert "stuck" in problems[1] and "unsolvable" in problems[1]
    assert "wrong" in problems[2] and "min_moves" in problems[2]
    assert not any("fine" in p for p in problems)


def test_check_levels_min_moves_too_large() -> None:
    problems = check_levels([Level("big", GOOD, 7)])
    assert len(problems) == 1 and "big" in problems[0] and "min_moves" in problems[0]


def test_check_levels_one_problem_per_level_at_most() -> None:
    problems = check_levels([Level("bad", "1 2 3 4\n1 2 3 99\n1 2 3 6\n1 2 3 6", 3)])
    assert len(problems) == 1 and "unsolvable" in problems[0]
    problems = check_levels([Level("bad", "nonsense", 3)])
    assert len(problems) == 1 and "invalid" in problems[0]


def test_check_levels_empty_list() -> None:
    assert check_levels([]) == []
