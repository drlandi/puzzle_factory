"""Tests for the latin square level loader and checker. Skipped until levels.py exists."""

from pathlib import Path

import pytest

pytest.importorskip("games.latin_square.levels")

from games.latin_square.levels import Level, check_levels, load_levels
from tests.games.latin_square.rules.oracle import minimum_moves

GOOD = "1234\n3412\n2143\n432."


def make_pack(tmp_path: Path, index: str, files: dict[str, str]) -> Path:
    (tmp_path / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (tmp_path / f"{name}.txt").write_text(text, encoding="utf-8")
    return tmp_path


def test_shipped_pack_loads_and_is_proven() -> None:
    levels = load_levels()
    assert 6 <= len(levels) <= 9
    assert check_levels(levels) == []
    names = [level.name for level in levels]
    assert len(set(names)) == len(names)


def test_shipped_minimums_match_the_independent_oracle() -> None:
    for level in load_levels():
        assert minimum_moves(level.text) == level.min_moves, level.name
        assert level.min_moves == level.text.count("."), level.name


def test_shipped_pack_shape() -> None:
    levels = load_levels()
    assert levels[0].min_moves <= 2
    assert max(level.min_moves for level in levels) >= 8
    assert all(not level.text.endswith("\n") for level in levels)
    assert [level.name for level in levels][:1] == ["first"]


def test_loading_order_text_and_trailing_newline(tmp_path: Path) -> None:
    pack = make_pack(
        tmp_path,
        "# comment\n\nb 1\na 2\n",
        {"a": "12..\n3412\n2143\n4321\n", "b": GOOD + "\n\n"},
    )
    levels = load_levels(pack)
    assert levels == [Level("b", GOOD, 1), Level("a", "12..\n3412\n2143\n4321", 2)]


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
    pack = make_pack(tmp_path, index + "\n", {index.split()[0]: GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_name_characters_allowed(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "level_2 1\n", {"level_2": GOOD})
    assert load_levels(pack)[0].name == "level_2"


def test_missing_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\nb 1\n", {"a": GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_unlisted_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\n", {"a": GOOD, "b": GOOD})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_check_levels_accepts_good_levels() -> None:
    assert check_levels([Level("ok", GOOD, 1), Level("two", "12..\n3412\n2143\n4321", 2)]) == []


def test_check_levels_reports_each_problem_with_the_name() -> None:
    levels = [
        Level("fine", GOOD, 1),
        Level("broken", "1234\n3412\n2143", 1),
        Level("stuck", "123.\n...4\n....\n....", 10),
        Level("wrong", GOOD, 5),
        Level("solved", "1234\n3412\n2143\n4321", 1),
    ]
    problems = check_levels(levels)
    assert len(problems) == 4
    assert "broken" in problems[0] and "invalid" in problems[0]
    assert "stuck" in problems[1] and "unsolvable" in problems[1]
    assert "wrong" in problems[2] and "min_moves" in problems[2]
    assert "solved" in problems[3] and "already solved" in problems[3]
    assert not any("fine" in p for p in problems)


def test_check_levels_reports_search_limit() -> None:
    text = "1...\n..3.\n.4..\n...2"
    problems = check_levels([Level("deep", text, 12)], max_states=3)
    assert len(problems) == 1 and "deep" in problems[0] and "search limit" in problems[0]


def test_an_already_solved_level_has_only_one_problem() -> None:
    problems = check_levels([Level("solved", "1234\n3412\n2143\n4321", 7)])
    assert len(problems) == 1 and "already solved" in problems[0]
    assert "min_moves" not in problems[0]
