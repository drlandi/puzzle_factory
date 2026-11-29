import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from parse import parse_level
from undo import Game

LEVELS = [
    "######\n#@$ .#\n######",
    "#######\n#  .  #\n# $@$ #\n#  .  #\n#######",
    "#####\n#   #\n# @ #\n#   #\n#####",
    "#@$.#\n#$.##\n#####",
]
MOVES = st.lists(st.sampled_from("UDLR"), max_size=40)


def test_new_game() -> None:
    state = parse_level(LEVELS[0])
    game = Game(state)
    assert game.state == state
    assert game.history_length == 0
    assert game.undo() is False


def test_move_updates_state_and_history() -> None:
    initial = parse_level(LEVELS[0])
    game = Game(initial)
    assert game.move("R") is True
    assert game.state != initial
    assert game.history_length == 1
    assert game.undo() is True
    assert game.state == initial
    assert game.history_length == 0
    assert game.undo() is False


def test_illegal_move_changes_nothing() -> None:
    initial = parse_level(LEVELS[0])
    game = Game(initial)
    assert game.move("U") is False
    assert game.state == initial
    assert game.history_length == 0
    assert game.undo() is False


def test_push_is_undone_including_the_box() -> None:
    initial = parse_level("#@$ .#")
    game = Game(initial)
    assert game.move("R") is True
    assert game.state.boxes == frozenset({(0, 3)})
    assert game.undo() is True
    assert game.state.boxes == frozenset({(0, 2)})
    assert game.state.player == (0, 1)


def test_undo_walks_back_in_reverse_order() -> None:
    game = Game(parse_level(LEVELS[2]))
    snapshots = [game.state]
    for move in "URDL":
        assert game.move(move) is True
        snapshots.append(game.state)
    assert game.history_length == 4
    for expected in reversed(snapshots[:-1]):
        assert game.undo() is True
        assert game.state == expected
    assert game.undo() is False


def test_unknown_move_raises_and_changes_nothing() -> None:
    game = Game(parse_level(LEVELS[2]))
    game.move("U")
    before = game.state
    with pytest.raises(ValueError):
        game.move("X")
    assert game.state == before
    assert game.history_length == 1


def test_games_do_not_share_history() -> None:
    first = Game(parse_level(LEVELS[2]))
    second = Game(parse_level(LEVELS[2]))
    assert first.move("U") is True
    assert second.history_length == 0
    assert second.undo() is False
    assert first.history_length == 1


def test_move_after_undo_works() -> None:
    game = Game(parse_level(LEVELS[2]))
    game.move("U")
    game.undo()
    assert game.move("D") is True
    assert game.history_length == 1


@settings(max_examples=150, deadline=None)
@given(level=st.sampled_from(LEVELS), moves=MOVES)
def test_undoing_everything_returns_to_the_start(level: str, moves: list[str]) -> None:
    initial = parse_level(level)
    game = Game(initial)
    successes = sum(1 for move in moves if game.move(move))
    assert game.history_length == successes
    for _ in range(successes):
        assert game.undo() is True
    assert game.state == initial
    assert game.undo() is False


@settings(max_examples=150, deadline=None)
@given(level=st.sampled_from(LEVELS), prefix=MOVES, move=st.sampled_from("UDLR"))
def test_move_then_undo_is_identity(level: str, prefix: list[str], move: str) -> None:
    game = Game(parse_level(level))
    for step in prefix:
        game.move(step)
    before = game.state
    length = game.history_length
    if game.move(move):
        assert game.history_length == length + 1
        assert game.undo() is True
    assert game.state == before
    assert game.history_length == length
