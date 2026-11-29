import pytest
from moves import apply_move, is_won
from parse import parse_level

OPEN = "#####\n#   #\n# @ #\n#   #\n#####"


def test_all_four_directions() -> None:
    state = parse_level(OPEN)
    expected = {"U": (1, 2), "D": (3, 2), "L": (2, 1), "R": (2, 3)}
    for move, cell in expected.items():
        moved = apply_move(state, move)
        assert moved is not None and moved.player == cell, move


def test_move_returns_new_state_and_keeps_the_rest() -> None:
    state = parse_level(OPEN)
    moved = apply_move(state, "U")
    assert moved is not None and moved is not state
    assert state.player == (2, 2)
    assert (moved.height, moved.width) == (state.height, state.width)
    assert moved.walls == state.walls and moved.goals == state.goals and moved.boxes == state.boxes


def test_walls_block() -> None:
    assert apply_move(parse_level("#@#"), "R") is None
    assert apply_move(parse_level("#@#"), "L") is None
    assert apply_move(parse_level("#\n@\n#"), "U") is None


def test_outside_the_grid_blocks() -> None:
    assert apply_move(parse_level("@"), "U") is None
    assert apply_move(parse_level("@"), "L") is None
    assert apply_move(parse_level("@"), "R") is None
    assert apply_move(parse_level("@"), "D") is None


def test_short_rows_are_floor_inside_the_grid() -> None:
    state = parse_level("#####\n#@\n#####")
    moved = apply_move(state, "R")
    assert moved is not None and moved.player == (1, 2)


def test_push_box_one_cell() -> None:
    state = parse_level("#@$ .#")
    moved = apply_move(state, "R")
    assert moved is not None
    assert moved.player == (0, 2) and moved.boxes == frozenset({(0, 3)})


def test_push_onto_goal_wins_and_is_won() -> None:
    state = parse_level("#@$.#")
    moved = apply_move(state, "R")
    assert moved is not None and is_won(moved)
    assert not is_won(state)


def test_push_into_wall_is_illegal() -> None:
    assert apply_move(parse_level("#@$#\n#. #"), "R") is None


def test_push_two_boxes_is_illegal() -> None:
    assert apply_move(parse_level("#@$$..#"), "R") is None


def test_push_out_of_the_grid_is_illegal() -> None:
    assert apply_move(parse_level(".\n@$"), "R") is None


def test_push_vertically() -> None:
    state = parse_level("#@#\n#$#\n#.#")
    moved = apply_move(state, "D")
    assert moved is not None
    assert moved.player == (1, 1) and moved.boxes == frozenset({(2, 1)}) and is_won(moved)


def test_pushing_a_box_off_a_goal() -> None:
    state = parse_level("#@* #")
    assert is_won(state)
    moved = apply_move(state, "R")
    assert moved is not None
    assert moved.boxes == frozenset({(0, 3)})
    assert moved.goals == frozenset({(0, 2)})
    assert not is_won(moved)


def test_walking_over_a_goal_is_allowed() -> None:
    state = parse_level("#@.$#")
    moved = apply_move(state, "R")
    assert moved is not None and moved.player == (0, 2) and moved.boxes == frozenset({(0, 3)})


def test_is_won_cases() -> None:
    assert is_won(parse_level("#@*#"))
    assert is_won(parse_level("#@#"))
    assert not is_won(parse_level("#@$.#"))
    assert not is_won(parse_level("#@*$.#"))


def test_invalid_move_letters_raise_value_error() -> None:
    state = parse_level(OPEN)
    for bad in ["X", "u", "", "UD", " ", "r"]:
        with pytest.raises(ValueError):
            apply_move(state, bad)


def test_two_step_solution() -> None:
    state = parse_level("######\n#@$ .#\n######")
    first = apply_move(state, "R")
    assert first is not None and not is_won(first)
    second = apply_move(first, "R")
    assert second is not None and is_won(second)
    assert apply_move(second, "R") is None
