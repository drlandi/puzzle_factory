"""Tests for the sliding puzzle level loader and level checker. Skipped until levels.py exists."""

from pathlib import Path

import pytest

pytest.importorskip("games.sliding_puzzle.levels")

from games.sliding_puzzle.levels import Level, check_levels, load_levels
from tests.games.sliding_puzzle.rules.oracle import minimum_moves


def make_pack(tmp_path: Path, index: str, files: dict[str, str]) -> Path:
    (tmp_path / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (tmp_path / f"{name}.txt").write_text(text, encoding="utf-8")
    return tmp_path


def test_shipped_pack_loads_and_is_proven() -> None:
    levels = load_levels()
    assert len(levels) >= 8
    assert check_levels(levels) == []
    names = [level.name for level in levels]
    assert len(set(names)) == len(names)


def test_shipped_minimums_match_the_independent_oracle() -> None:
    for level in load_levels():
        assert minimum_moves(level.text) == level.min_moves, level.name


def test_shipped_pack_has_a_gentle_start_and_a_hard_end() -> None:
    levels = load_levels()
    assert levels[0].min_moves <= 3
    assert max(level.min_moves for level in levels) >= 25
    sizes = {len(level.text.split("\n")) for level in levels}
    assert {2, 3} <= sizes


def test_loading_order_text_and_trailing_newline(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "# comment\n\nb 1\na 1\n", {"a": "1 2\n. 3\n", "b": "1 2\n3 .\n\n"})
    levels = load_levels(pack)
    assert levels == [Level("b", "1 2\n3 .", 1), Level("a", "1 2\n. 3", 1)]


@pytest.mark.parametrize(
    "index",
    [
        "a",
        "a 1 2",
        "a one",
        "a -1",
        "a 0",
        "a +1",
        "a ١",
        "A 1",
        "a-b 1",
        "a.b 1",
        "a 1\na 1",
        "ü 1",
        "a 1.5",
        "a  1x",
    ],
)
def test_bad_index_lines_are_rejected(tmp_path: Path, index: str) -> None:
    # the level file for the name on the line exists, so only the bad line can be the reason
    pack = make_pack(tmp_path, index + "\n", {index.split()[0]: "1 2\n. 3"})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_name_characters_allowed(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "level_2 1\n", {"level_2": "1 2\n. 3"})
    assert load_levels(pack)[0].name == "level_2"


def test_missing_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\nb 1\n", {"a": "1 2\n. 3"})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_unlisted_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\n", {"a": "1 2\n. 3", "b": "1 2\n. 3"})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_check_levels_accepts_good_levels() -> None:
    assert check_levels([Level("ok", "1 2\n. 3", 1), Level("two", "1 .\n3 2", 1)]) == []


def test_check_levels_reports_each_problem_with_the_name() -> None:
    levels = [
        Level("fine", "1 2\n. 3", 1),
        Level("broken", "1 2\n3", 1),
        Level("stuck", "2 1\n3 .", 1),
        Level("wrong", "1 2\n. 3", 5),
        Level("solved", "1 2\n3 .", 1),
    ]
    problems = check_levels(levels)
    assert len(problems) == 4
    assert "broken" in problems[0] and "invalid" in problems[0]
    assert "stuck" in problems[1] and "unsolvable" in problems[1]
    assert "wrong" in problems[2] and "min_moves" in problems[2]
    assert "solved" in problems[3] and "already solved" in problems[3]
    assert not any("fine" in p for p in problems)


def test_check_levels_reports_search_limit() -> None:
    problems = check_levels([Level("deep", "6 4 7\n8 5 .\n3 2 1", 31)], max_states=50)
    assert len(problems) == 1 and "deep" in problems[0] and "search limit" in problems[0]


def test_an_already_solved_level_has_only_one_problem() -> None:
    problems = check_levels([Level("solved", "1 2\n3 .", 7)])
    assert len(problems) == 1 and "already solved" in problems[0]
