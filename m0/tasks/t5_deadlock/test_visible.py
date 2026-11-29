from deadlock import dead_squares, is_deadlocked
from parse import parse_level

CORRIDOR = "#@$ .#"


def test_corridor_dead_squares() -> None:
    assert dead_squares(parse_level(CORRIDOR)) == frozenset({(0, 1)})


def test_box_on_alive_square_is_not_deadlocked() -> None:
    assert not is_deadlocked(parse_level(CORRIDOR))


def test_box_in_corner_is_deadlocked() -> None:
    assert is_deadlocked(parse_level("#####\n#$  #\n#  .#\n#  @#\n#####"))
