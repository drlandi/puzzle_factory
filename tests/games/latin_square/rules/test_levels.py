"""Tests for the Latin square level loader and checker. Skipped until levels.py exists."""

from pathlib import Path

import pytest

pytest.importorskip("games.latin_square.levels")

from games.latin_square.levels import Level, check_levels, load_levels
from tests.games.latin_square.rules.oracle import first_solution, minimum_moves, solution_count

TINY = "123.\n3412\n2143\n4321"


def make_pack(tmp_path: Path, index: str, files: dict[str, str]) -> Path:
    (tmp_path / "index.txt").write_text(index, encoding="utf-8")
    for name, text in files.items():
        (tmp_path / f"{name}.txt").write_text(text, encoding="utf-8")
    return tmp_path


def test_level_is_a_frozen_dataclass() -> None:
    level = Level("a", "x", 1)
    assert (level.name, level.text, level.min_moves) == ("a", "x", 1)
    with pytest.raises(AttributeError):
        level.name = "b"  # type: ignore[misc]


def test_shipped_pack_loads_and_is_proven() -> None:
    levels = load_levels()
    assert 6 <= len(levels) <= 9
    assert check_levels(levels) == []
    names = [level.name for level in levels]
    assert len(set(names)) == len(names)
    assert names[0] == "tiny"


def test_shipped_levels_are_unique_and_minimums_match_the_oracle() -> None:
    for level in load_levels():
        assert solution_count(level.text) == 1, level.name
        assert minimum_moves(level.text) == level.min_moves, level.name
        assert level.min_moves == level.text.count("."), level.name
        assert first_solution(level.text) is not None


def test_shipped_pack_has_a_gentle_start_and_a_hard_end() -> None:
    levels = load_levels()
    assert levels[0].min_moves <= 2
    assert levels[-1].min_moves >= 10
    counts = [level.min_moves for level in levels]
    assert counts == sorted(counts)


def test_loading_order_text_and_trailing_newline(tmp_path: Path) -> None:
    pack = make_pack(
        tmp_path,
        "# comment\n\nb 1\na 1\n",
        {"a": TINY + "\n", "b": "1234\n3412\n2143\n432.\n\n"},
    )
    levels = load_levels(pack)
    assert levels == [
        Level("b", "1234\n3412\n2143\n432.", 1),
        Level("a", TINY, 1),
    ]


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
        "a1",
    ],
)
def test_bad_index_lines_are_rejected(tmp_path: Path, index: str) -> None:
    pack = make_pack(tmp_path, index + "\n", {index.split()[0]: TINY})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_name_characters_allowed(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "level_2 1\n", {"level_2": TINY})
    assert load_levels(pack)[0].name == "level_2"


def test_missing_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\nb 1\n", {"a": TINY})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_unlisted_level_file_is_rejected(tmp_path: Path) -> None:
    pack = make_pack(tmp_path, "a 1\n", {"a": TINY, "b": TINY})
    with pytest.raises(ValueError):
        load_levels(pack)


def test_check_levels_accepts_good_levels() -> None:
    good = [
        Level("ok", TINY, 1),
        Level("two", "123.\n3412\n2143\n432.", 2),
    ]
    assert check_levels(good) == []


def test_check_levels_reports_each_problem_with_the_name() -> None:
    levels = [
        Level("fine", TINY, 1),
        Level("broken", "123.\n3412\n2143", 1),
        Level("stuck", "11..\n....\n....\n....", 12),
        Level("wrong", TINY, 5),
        Level("solved", "1234\n3412\n2143\n4321", 1),
        Level("many", "1...\n....\n....\n....", 15),
    ]
    problems = check_levels(levels)
    assert len(problems) == 5
    assert "broken" in problems[0] and "invalid" in problems[0]
    assert "stuck" in problems[1] and "unsolvable" in problems[1]
    assert "wrong" in problems[2] and "min_moves" in problems[2]
    assert "solved" in problems[3] and "already solved" in problems[3]
    assert "many" in problems[4] and "not unique" in problems[4]
    assert "unsolvable" not in problems[4]
    assert not any("fine" in p for p in problems)


def test_check_levels_reports_search_limit() -> None:
    problems = check_levels([Level("deep", "1...\n..3.\n.4..\n...2", 12)], max_states=1)
    assert len(problems) == 1 and "deep" in problems[0] and "search limit" in problems[0]


def test_an_already_solved_level_has_only_one_problem() -> None:
    problems = check_levels([Level("solved", "1234\n3412\n2143\n4321", 7)])
    assert len(problems) == 1 and "already solved" in problems[0]
    assert "min_moves" not in problems[0]


def test_unique_but_wrong_min_moves_reports_min_moves_only() -> None:
    problems = check_levels([Level("off", TINY, 2)])
    assert len(problems) == 1 and "min_moves" in problems[0] and "off" in problems[0]


def test_check_order_invalid_before_everything_else() -> None:
    problems = check_levels([Level("bad", "xxxx\n....\n....\n....", 99)])
    assert len(problems) == 1 and "invalid" in problems[0]


def test_not_unique_comes_before_min_moves() -> None:
    problems = check_levels([Level("loose", "12..\n....\n....\n....", 1)])
    assert len(problems) == 1 and "not unique" in problems[0]
