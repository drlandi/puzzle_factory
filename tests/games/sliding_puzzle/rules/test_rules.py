"""Tests for the sliding puzzle rules. Human-approved by merging. Skipped until games/sliding_puzzle/rules.py exists."""

import itertools
import random
from typing import Any

import pytest

pytest.importorskip("games.sliding_puzzle.rules")

from engine.base import Game, IllegalMoveError
from games.sliding_puzzle.rules import SlidingGame, SlidingState, is_solvable
from tests.games.sliding_puzzle.rules.oracle import distances, goal, render

GOAL3 = "1 2 3\n4 5 6\n7 8 ."


def after(text: str, moves: str) -> str:
    game = SlidingGame(text)
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return game.serialize(state)


def state_of(height: int, width: int, tiles: tuple[int, ...]) -> SlidingState:
    return SlidingGame(render(height, width, tiles)).initial_state()


def test_is_a_game() -> None:
    assert isinstance(SlidingGame(GOAL3), Game)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n\n",
        "1 2 3",  # one row
        "1\n2\n3\n.",  # one column
        "1 2\n3 .\n4 5\n6 7\n8 9",  # five rows
        "1 2 3 4 5\n6 7 8 9 .",  # five columns
        "1 2 3\n4 .",  # ragged
        "1 2\n3 3",  # duplicate and missing
        "1 2\n. .",  # two empty cells
        "1 2\n3 4",  # no empty cell
        "0 1\n2 3",  # zero is not a tile
        "01 2\n3 .",  # leading zero
        "+1 2\n3 .",
        "-1 2\n3 .",
        "١ 2\n3 .",  # Arabic-Indic one: int() accepts it, we do not
        "1  2\n3 .",  # two spaces
        "1 2 \n3 .",  # trailing space
        " 1 2\n3 .",  # leading space
        "1\t2\n3 .",
        "1 2\n\n3 .",  # blank line between rows
        "1 2\n3 5",  # tile too large
        "1 2\n3 x",
        "1,2\n3 .",
    ],
)
def test_invalid_levels_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        SlidingGame(text)


def test_size_limits_are_allowed() -> None:
    four = render(4, 4, goal(4, 4))
    assert SlidingGame(four).serialize(SlidingGame(four).initial_state()) == four
    two = "1 2\n3 ."
    assert SlidingGame(two).initial_state().tiles == (1, 2, 3, 0)
    wide = "1 2 3 4\n5 6 7 ."
    assert SlidingGame(wide).initial_state().width == 4


def test_blank_lines_around_the_level_and_trailing_newline_are_ignored() -> None:
    assert (
        SlidingGame("\n\n1 2\n3 .\n\n").initial_state() == SlidingGame("1 2\n3 .").initial_state()
    )


def test_initial_state_fields() -> None:
    state = SlidingGame("2 . 3\n1 5 4").initial_state()
    assert isinstance(state, SlidingState)
    assert (state.height, state.width, state.tiles) == (2, 3, (2, 0, 3, 1, 5, 4))


def test_state_is_frozen_hashable_and_compared_by_value() -> None:
    a = SlidingGame(GOAL3).initial_state()
    b = SlidingGame(GOAL3).initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(AttributeError):
        a.height = 5  # type: ignore[misc]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1 2 3\n4 5 6\n7 8 .", ["U", "L"]),  # bottom-right corner
        (". 2 3\n4 5 6\n7 8 1", ["D", "R"]),  # top-left corner
        ("1 . 3\n4 5 6\n7 8 2", ["D", "L", "R"]),  # top edge
        ("1 2 3\n. 5 6\n7 8 4", ["U", "D", "R"]),  # left edge
        ("1 2 3\n4 . 6\n7 8 5", ["U", "D", "L", "R"]),  # centre: fixed order
        ("1 2 3\n4 5 .\n7 8 6", ["U", "D", "L"]),  # right edge
        ("1 2 3\n4 5 6\n7 . 8", ["U", "L", "R"]),  # bottom edge
    ],
)
def test_legal_moves_and_their_order(text: str, expected: list[str]) -> None:
    game = SlidingGame(text)
    assert game.legal_moves(game.initial_state()) == expected


def test_moves_swap_the_empty_cell_with_its_neighbour() -> None:
    assert after(GOAL3, "U") == "1 2 3\n4 5 .\n7 8 6"
    assert after(GOAL3, "L") == "1 2 3\n4 5 6\n7 . 8"
    assert after("1 2 3\n4 . 6\n7 8 5", "D") == "1 2 3\n4 8 6\n7 . 5"
    assert after("1 2 3\n4 . 6\n7 8 5", "R") == "1 2 3\n4 6 .\n7 8 5"
    assert after("1 2 3\n4 . 6\n7 8 5", "UL") == ". 1 3\n4 2 6\n7 8 5"


def test_a_longer_walk_of_the_empty_cell() -> None:
    assert after(GOAL3, "UULL") == ". 1 2\n4 5 3\n7 8 6"
    assert after(GOAL3, "ULDR") == "1 2 3\n4 8 5\n7 6 ."


def test_walking_the_empty_cell_around_a_two_by_two() -> None:
    assert after("1 2\n3 .", "U") == "1 .\n3 2"
    assert after("1 2\n3 .", "UL") == ". 1\n3 2"
    assert after("1 2\n3 .", "ULD") == "3 1\n. 2"
    assert after("1 2\n3 .", "ULDR") == "3 1\n2 ."


def test_a_move_and_its_opposite_restore_the_state() -> None:
    game = SlidingGame("1 2 3\n4 . 6\n7 8 5")
    start = game.initial_state()
    for move, back in [("U", "D"), ("D", "U"), ("L", "R"), ("R", "L")]:
        assert game.apply(game.apply(start, move), back) == start


def test_apply_returns_a_new_state_and_keeps_the_old_one() -> None:
    game = SlidingGame(GOAL3)
    start = game.initial_state()
    after_move = game.apply(start, "U")
    assert after_move is not start and start.tiles == (1, 2, 3, 4, 5, 6, 7, 8, 0)


@pytest.mark.parametrize("move", ["D", "R", "X", "u", "UU", "", "U ", None, 1, ("U",), ["U"], b"U"])
def test_illegal_moves_raise(move: Any) -> None:
    game = SlidingGame(GOAL3)  # the empty cell is bottom-right, so D and R leave the board
    with pytest.raises(IllegalMoveError):
        game.apply(game.initial_state(), move)


def test_a_move_off_the_board_is_illegal_in_every_corner() -> None:
    game = SlidingGame(". 2 3\n4 5 6\n7 8 1")
    for move in "UL":
        with pytest.raises(IllegalMoveError):
            game.apply(game.initial_state(), move)


def test_is_won_only_for_the_goal() -> None:
    game = SlidingGame(GOAL3)
    assert game.is_won(game.initial_state())
    assert not game.is_won(game.apply(game.initial_state(), "U"))
    assert not game.is_won(SlidingGame("2 1 3\n4 5 6\n7 8 .").initial_state())
    assert not game.is_won(SlidingGame(". 1 2\n3 4 5\n6 7 8").initial_state())
    for h, w in [(2, 2), (2, 3), (3, 4), (4, 4)]:
        goal_game = SlidingGame(render(h, w, goal(h, w)))
        assert goal_game.is_won(goal_game.initial_state())


def test_serialize_uses_single_spaces_and_round_trips() -> None:
    game = SlidingGame("10 11 12 13\n9 8 7 6\n5 4 3 2\n1 14 15 .")
    state = game.initial_state()
    assert game.serialize(state) == "10 11 12 13\n9 8 7 6\n5 4 3 2\n1 14 15 ."
    assert game.deserialize(game.serialize(state)) == state


def test_round_trip_after_moves() -> None:
    game = SlidingGame(GOAL3)
    state = game.initial_state()
    for move in "ULULDR":
        state = game.apply(state, move)
        assert game.deserialize(game.serialize(state)) == state


def test_deserialize_invalid_text_raises_value_error() -> None:
    game = SlidingGame(GOAL3)
    for bad in ["", "1 2\n3", "1 2\n3 3", "a b\nc ."]:
        with pytest.raises(ValueError):
            game.deserialize(bad)


# ---- solvability, checked against exhaustive search ------------------------------------------


def test_the_goal_is_solvable_and_a_single_swap_is_not() -> None:
    assert is_solvable(state_of(3, 3, goal(3, 3)))
    assert not is_solvable(state_of(3, 3, (2, 1, 3, 4, 5, 6, 7, 8, 0)))
    assert not is_solvable(state_of(2, 2, (2, 1, 3, 0)))
    assert not is_solvable(state_of(4, 4, (*range(1, 14), 15, 14, 0)))  # the famous 15-14 puzzle


@pytest.mark.parametrize(("height", "width"), [(2, 2), (2, 3), (3, 2), (2, 4), (4, 2), (3, 3)])
def test_is_solvable_agrees_with_reachability_for_every_arrangement(
    height: int, width: int
) -> None:
    reachable = distances(height, width)
    n = height * width
    seen = 0
    for tiles in itertools.permutations(range(n)):
        assert is_solvable(state_of(height, width, tiles)) == (tiles in reachable), tiles
        seen += 1
    assert seen > 0


def test_every_move_keeps_solvability_on_a_four_by_four() -> None:
    game = SlidingGame(render(4, 4, goal(4, 4)))
    rng = random.Random(1)
    state = game.initial_state()
    for _ in range(300):
        state = game.apply(state, rng.choice(game.legal_moves(state)))
        assert is_solvable(state)
    swapped = list(state.tiles)
    first, second = [i for i, t in enumerate(swapped) if t][:2]
    swapped[first], swapped[second] = swapped[second], swapped[first]
    assert not is_solvable(state_of(4, 4, tuple(swapped)))


def test_even_width_depends_on_the_row_of_the_empty_cell() -> None:
    # 2x2: the empty cell on the top row with an odd number of inversions is solvable
    assert is_solvable(state_of(2, 2, (0, 2, 1, 3))) == (
        state_of(2, 2, (0, 2, 1, 3)).tiles in distances(2, 2)
    )
    assert is_solvable(state_of(2, 2, (1, 0, 3, 2)))
    assert not is_solvable(state_of(2, 2, (1, 0, 2, 3)))
