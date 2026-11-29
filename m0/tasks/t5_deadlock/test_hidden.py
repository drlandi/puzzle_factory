from deadlock import dead_squares, is_deadlocked
from parse import parse_level

ROOM = "#######\n#     #\n#     #\n#  .  #\n#     #\n#@    #\n#######"
ROOM_RING = frozenset(
    {(1, c) for c in range(1, 6)}
    | {(5, c) for c in range(1, 6)}
    | {(r, 1) for r in range(2, 5)}
    | {(r, 5) for r in range(2, 5)}
)


def room_with_box(row: int, col: int) -> str:
    lines = [list(line) for line in ROOM.split("\n")]
    lines[row][col] = "$"
    return "\n".join("".join(line) for line in lines)


def test_room_dead_squares_are_the_border_ring() -> None:
    assert dead_squares(parse_level(room_with_box(2, 2))) == ROOM_RING
    assert len(ROOM_RING) == 16


def test_room_boxes_on_ring_are_deadlocked_inside_are_not() -> None:
    for cell in [(1, 1), (1, 3), (3, 1), (5, 5), (2, 5)]:
        assert is_deadlocked(parse_level(room_with_box(*cell))), cell
    for cell in [(2, 2), (2, 3), (4, 4), (3, 4)]:
        assert not is_deadlocked(parse_level(room_with_box(*cell))), cell


def test_goal_on_the_top_wall_keeps_row_and_column_alive() -> None:
    level = "#######\n#.    #\n#  $  #\n#   @ #\n#######"
    expected = frozenset({(1, 5), (2, 5)} | {(3, c) for c in range(1, 6)})
    assert dead_squares(parse_level(level)) == expected
    assert not is_deadlocked(parse_level(level))
    assert is_deadlocked(parse_level("#######\n#.    #\n#     #\n#  $@ #\n#######"))


def test_l_shaped_level() -> None:
    level = "####\n#. #\n#$ #\n#@ #\n####"
    assert dead_squares(parse_level(level)) == frozenset({(1, 2), (2, 2), (3, 1), (3, 2)})
    assert not is_deadlocked(parse_level(level))


def test_corridor() -> None:
    assert dead_squares(parse_level("#@$ .#")) == frozenset({(0, 1)})


def test_grid_edge_is_not_floor() -> None:
    # No walls at all: the cell behind (0, 0) is outside the grid, so (0, 0) cannot push right.
    assert dead_squares(parse_level("@ $.")) == frozenset({(0, 0)})


def test_short_rows_count_as_floor() -> None:
    assert dead_squares(parse_level("#####\n#@\n#####")) == frozenset(
        {(1, 1), (1, 2), (1, 3), (1, 4)}
    )


def test_no_goals_means_everything_is_dead_and_walls_never_are() -> None:
    state = parse_level("###\n#@#\n###")
    assert dead_squares(state) == frozenset({(1, 1)})
    assert not is_deadlocked(state)


def test_box_on_a_goal_is_never_deadlocked() -> None:
    state = parse_level("#*@#")
    assert dead_squares(state) == frozenset({(0, 2)})
    assert not is_deadlocked(state)


def test_two_goals_a_box_between_is_fine() -> None:
    level = "#######\n# .$* #\n#  @  #\n#######"
    assert not is_deadlocked(parse_level(level))


def test_result_types() -> None:
    state = parse_level("#@$ .#")
    assert isinstance(dead_squares(state), frozenset)
    assert is_deadlocked(state) is False
