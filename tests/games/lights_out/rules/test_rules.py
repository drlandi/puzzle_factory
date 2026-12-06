"""Tests for the Lights Out rules. Human-approved by merging. Skipped until games/lights_out/rules.py exists."""

from typing import Any

import pytest

pytest.importorskip("games.lights_out.rules")

from engine.base import Game, IllegalMoveError
from games.lights_out.rules import LightsOutGame, LightsOutState

OFF3 = "000\n000\n000"


def press(text: str, *cells: tuple[int, int]) -> str:
    game = LightsOutGame(text)
    state = game.initial_state()
    for cell in cells:
        state = game.apply(state, cell)
    return game.serialize(state)


def test_is_a_game() -> None:
    assert isinstance(LightsOutGame(OFF3), Game)


@pytest.mark.parametrize(
    "text",
    ["", "\n\n", "012", "0 1", "01\n0", "a", "0" * 10, "\n".join(["00"] * 10), "01\n10\nx0"],
)
def test_invalid_levels_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        LightsOutGame(text)


def test_the_nine_by_nine_limit_is_allowed() -> None:
    text = "\n".join(["0" * 9] * 9)
    game = LightsOutGame(text)
    assert game.serialize(game.initial_state()) == text


def test_one_by_one_is_valid_and_pressing_it_toggles_it() -> None:
    assert press("0", (0, 0)) == "1"
    assert press("1", (0, 0)) == "0"


def test_blank_lines_and_trailing_newline_are_ignored() -> None:
    assert LightsOutGame("\n\n010\n101\n\n").initial_state() == LightsOutGame("010\n101").initial_state()


def test_initial_state_fields() -> None:
    state = LightsOutGame("010\n101").initial_state()
    assert isinstance(state, LightsOutState)
    assert (state.height, state.width) == (2, 3)
    assert state.lit == frozenset({(0, 1), (1, 0), (1, 2)})


def test_state_is_frozen_hashable_and_compared_by_value() -> None:
    a = LightsOutGame("01\n10").initial_state()
    b = LightsOutGame("01\n10").initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(AttributeError):
        a.height = 5  # type: ignore[misc]


def test_legal_moves_are_every_cell_in_row_major_order() -> None:
    game = LightsOutGame("000\n000")
    assert game.legal_moves(game.initial_state()) == [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2)]


def test_legal_moves_do_not_depend_on_which_lights_are_on() -> None:
    game = LightsOutGame("111\n111")
    assert len(game.legal_moves(game.initial_state())) == 6


def test_center_press_toggles_a_plus_shape() -> None:
    assert press(OFF3, (1, 1)) == "010\n111\n010"


def test_corner_press_toggles_three_cells() -> None:
    assert press(OFF3, (0, 0)) == "110\n100\n000"
    assert press(OFF3, (2, 2)) == "000\n001\n011"


def test_edge_press_toggles_four_cells() -> None:
    assert press(OFF3, (0, 1)) == "111\n010\n000"
    assert press(OFF3, (1, 0)) == "100\n110\n100"


def test_the_grid_does_not_wrap() -> None:
    assert press("000", (0, 0)) == "110"
    assert press("000", (0, 2)) == "011"
    assert press("0\n0\n0", (0, 0)) == "1\n1\n0"


def test_pressing_a_lit_cell_turns_it_off_and_flips_neighbours_both_ways() -> None:
    assert press("111\n111\n111", (1, 1)) == "101\n000\n101"


def test_rectangular_grid_uses_row_and_column_correctly() -> None:
    assert press("0000\n0000", (1, 3)) == "0001\n0011"
    assert press("0000\n0000", (0, 1)) == "1110\n0100"


def test_pressing_twice_restores_the_state() -> None:
    game = LightsOutGame("101\n010\n111")
    start = game.initial_state()
    assert game.apply(game.apply(start, (1, 2)), (1, 2)) == start


def test_presses_commute() -> None:
    assert press(OFF3, (0, 0), (2, 1)) == press(OFF3, (2, 1), (0, 0))


def test_apply_returns_a_new_state_and_keeps_the_old_one() -> None:
    game = LightsOutGame(OFF3)
    start = game.initial_state()
    after = game.apply(start, (1, 1))
    assert after is not start and start.lit == frozenset() and len(after.lit) == 5


@pytest.mark.parametrize(
    "move",
    [(3, 0), (0, 3), (-1, 0), (0, -1), (True, 0), (0, False), (0, 0, 0), (0,), [0, 0], "0,0", (0.0, 0), None, ("a", "b")],
)
def test_illegal_moves_raise(move: Any) -> None:
    game = LightsOutGame(OFF3)
    with pytest.raises(IllegalMoveError):
        game.apply(game.initial_state(), move)


def test_is_won_exactly_when_nothing_is_lit() -> None:
    game = LightsOutGame(OFF3)
    assert game.is_won(game.initial_state())
    assert not game.is_won(game.apply(game.initial_state(), (0, 0)))
    assert not game.is_won(LightsOutGame("000\n000\n001").initial_state())


def test_serialize_round_trips_for_states_reached_by_moves() -> None:
    game = LightsOutGame("101\n010\n111")
    state = game.initial_state()
    for cell in [(0, 0), (2, 1), (1, 1), (0, 2)]:
        state = game.apply(state, cell)
        assert game.deserialize(game.serialize(state)) == state


def test_serialize_has_no_trailing_newline() -> None:
    game = LightsOutGame("10\n01")
    assert game.serialize(game.initial_state()) == "10\n01"


def test_deserialize_invalid_text_raises_value_error() -> None:
    game = LightsOutGame(OFF3)
    for bad in ["", "01\n0", "0x1"]:
        with pytest.raises(ValueError):
            game.deserialize(bad)
