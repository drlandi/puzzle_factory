from parse import parse_level
from undo import Game


def test_move_then_undo_restores_state() -> None:
    initial = parse_level("#@$ .#")
    game = Game(initial)
    assert game.move("R") is True
    assert game.state != initial
    assert game.undo() is True
    assert game.state == initial


def test_illegal_move_is_not_recorded() -> None:
    game = Game(parse_level("#@#"))
    assert game.move("R") is False
    assert game.history_length == 0
    assert game.undo() is False
