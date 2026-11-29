import pytest
from moves import apply_move, is_won
from parse import parse_level
from solver import solve

# (name, level, length of a shortest solution)
SOLVABLE = [
    ("walk_around", "#######\n#     #\n# $@  #\n#  .  #\n#######", 6),
    ("two_boxes", "#######\n#  .  #\n# $@$ #\n#  .  #\n#######", 16),
    ("corridor", "########\n#@ $  .#\n#      #\n########", 4),
    ("bigger", "#########\n#   #   #\n# $   $ #\n#  @.#. #\n#   #   #\n#########", 14),
    ("three", "#########\n# . . . #\n#  $$$  #\n#   @   #\n#########", 11),
    ("big_three", "#########\n#       #\n#  $ $  #\n# @  $  #\n# . . . #\n#       #\n#########", 18),
    ("one_push", "#@$.#", 1),
    ("two_steps", "#@ $.#", 2),
]
UNSOLVABLE = [
    "#@$#\n#. #",
    "#####\n#@  #\n# $ #\n#  $#\n#.. #\n#####",
]


@pytest.mark.parametrize(("name", "level", "length"), SOLVABLE)
def test_shortest_valid_solution(name: str, level: str, length: int) -> None:
    state = parse_level(level)
    solution = solve(state)
    assert isinstance(solution, str), name
    assert set(solution) <= set("UDLR"), name
    current = state
    for move in solution:
        following = apply_move(current, move)
        assert following is not None, f"{name}: illegal move {move}"
        current = following
    assert is_won(current), name
    assert len(solution) == length, f"{name}: expected {length} moves, got {len(solution)}"


@pytest.mark.parametrize("level", UNSOLVABLE)
def test_unsolvable_levels_return_none(level: str) -> None:
    assert solve(parse_level(level)) is None


def test_already_won_returns_empty_string() -> None:
    assert solve(parse_level("#@*#")) == ""
    assert solve(parse_level("#@#")) == ""
    assert solve(parse_level("#@**#")) == ""


def test_input_is_not_modified() -> None:
    state = parse_level(SOLVABLE[0][1])
    before = (state.player, state.boxes, state.walls, state.goals)
    solve(state)
    assert (state.player, state.boxes, state.walls, state.goals) == before
