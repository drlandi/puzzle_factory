from moves import apply_move, is_won
from parse import parse_level
from solver import solve


def replay(level: str, moves: str) -> bool:
    state = parse_level(level)
    for move in moves:
        following = apply_move(state, move)
        if following is None:
            return False
        state = following
    return is_won(state)


def test_already_won() -> None:
    assert solve(parse_level("#@*#")) == ""


def test_one_push() -> None:
    assert solve(parse_level("#@$.#")) == "R"


def test_walk_then_push() -> None:
    solution = solve(parse_level("#@ $.#"))
    assert solution == "RR"
    assert replay("#@ $.#", solution)


def test_unsolvable_returns_none() -> None:
    assert solve(parse_level("#@$#\n#. #")) is None
