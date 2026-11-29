import pytest
from parse import parse_level
from state import LevelError, State

SIMPLE = "#####\n#@$.#\n#####"


def expect_error(text: str, code: str) -> None:
    with pytest.raises(LevelError) as info:
        parse_level(text)
    assert info.value.code == code


def test_simple_level_exact_state() -> None:
    walls = frozenset({(0, c) for c in range(5)} | {(2, c) for c in range(5)} | {(1, 0), (1, 4)})
    assert parse_level(SIMPLE) == State(3, 5, walls, frozenset({(1, 3)}), frozenset({(1, 2)}), (1, 1))


def test_player_coordinates_are_row_then_column() -> None:
    state = parse_level("#####\n#.$@#\n#####")
    assert state.player == (1, 3)
    assert state.boxes == frozenset({(1, 2)})
    assert state.goals == frozenset({(1, 1)})


def test_trailing_newline_is_ignored() -> None:
    assert parse_level(SIMPLE + "\n") == parse_level(SIMPLE)


def test_blank_edge_lines_are_dropped() -> None:
    assert parse_level("\n  \n" + SIMPLE + "\n   \n\n") == parse_level(SIMPLE)


def test_blank_middle_line_is_kept_as_floor_row() -> None:
    state = parse_level("#@$.#\n\n#####")
    assert state.height == 3
    assert state.walls == frozenset({(0, 0), (0, 4)} | {(2, c) for c in range(5)})


def test_star_is_box_and_goal_plus_is_player_and_goal() -> None:
    state = parse_level("+$*")
    assert state.player == (0, 0)
    assert state.boxes == frozenset({(0, 1), (0, 2)})
    assert state.goals == frozenset({(0, 0), (0, 2)})
    assert (state.height, state.width) == (1, 3)


def test_ragged_rows_use_longest_width() -> None:
    state = parse_level("####\n#@$.\n###")
    assert (state.height, state.width) == (3, 4)
    assert state.walls == frozenset({(0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (2, 0), (2, 1), (2, 2)})


def test_trailing_spaces_count_toward_width() -> None:
    assert parse_level("#@$.#   \n#####").width == 8


def test_leading_spaces_are_floor_not_stripped() -> None:
    state = parse_level("  #\n @$.#")
    assert state.width == 5
    assert state.walls == frozenset({(0, 2), (1, 4)})
    assert state.player == (1, 1)
    assert state.boxes == frozenset({(1, 2)})
    assert state.goals == frozenset({(1, 3)})


def test_level_without_boxes_is_valid() -> None:
    state = parse_level("#@#")
    assert state.boxes == frozenset() and state.goals == frozenset()


def test_empty_inputs() -> None:
    expect_error("", "empty")
    expect_error("   \n  \n", "empty")
    expect_error("\n\n", "empty")


def test_bad_characters() -> None:
    expect_error("#@x.$#", "bad_char")
    expect_error("#\t@$.#", "bad_char")
    expect_error("#@$.#\r\n#####", "bad_char")
    expect_error("#@$.#\n#1###", "bad_char")


def test_player_count() -> None:
    expect_error("#$.#", "no_player")
    expect_error("#@@$.#", "multiple_players")
    expect_error("#@+$.#", "multiple_players")
    expect_error("#@@#", "multiple_players")


def test_box_goal_mismatch() -> None:
    expect_error("#@$#", "box_goal_mismatch")
    expect_error("#@..$#", "box_goal_mismatch")
    expect_error("#@*.#", "box_goal_mismatch")


def test_first_problem_in_rule_order_is_reported() -> None:
    expect_error("#x$.#", "bad_char")  # bad char and no player
    expect_error("#$#", "no_player")  # no player and mismatch
    expect_error("#@@$#", "multiple_players")  # two players and mismatch
    expect_error("x", "bad_char")


def test_error_is_a_value_error() -> None:
    with pytest.raises(ValueError):
        parse_level("")


def test_state_is_hashable_and_equal_for_equal_input() -> None:
    assert hash(parse_level(SIMPLE)) == hash(parse_level(SIMPLE))
    assert isinstance(parse_level(SIMPLE).walls, frozenset)
