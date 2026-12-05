import pytest

from engine.base import Game, IllegalMoveError


def test_game_is_abstract() -> None:
    with pytest.raises(TypeError):
        Game()  # type: ignore[abstract]


def test_illegal_move_error_is_a_value_error() -> None:
    assert issubclass(IllegalMoveError, ValueError)
