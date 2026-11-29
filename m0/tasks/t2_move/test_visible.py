from moves import apply_move, is_won
from parse import parse_level


def test_walk_on_floor() -> None:
    state = parse_level("#####\n#@  #\n#####")
    moved = apply_move(state, "R")
    assert moved is not None and moved.player == (1, 2)


def test_push_box_onto_goal_wins() -> None:
    state = parse_level("#@$.#")
    assert not is_won(state)
    moved = apply_move(state, "R")
    assert moved is not None
    assert moved.boxes == frozenset({(0, 3)})
    assert is_won(moved)


def test_wall_blocks_move() -> None:
    assert apply_move(parse_level("#@#"), "R") is None
