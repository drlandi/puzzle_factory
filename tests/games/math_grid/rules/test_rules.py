"""Tests for the math grid rules. Skipped until games/math_grid/rules.py exists."""

import itertools
from typing import Any

import pytest

pytest.importorskip("games.math_grid.rules")

from engine.base import Game, IllegalMoveError
from games.math_grid.rules import MathGridGame, MathGridState, evaluate_row, is_solvable
from tests.games.math_grid.rules.oracle import PAIRS, evaluate, solvable

LEVEL = "1 2 3 4\n1 2 4 -2\n1 2 3 7\n4 3 2 -2"
EMPTY_OPS = (("", ""), ("", ""), ("", ""))


def play(game: MathGridGame, moves: list[tuple[int, int, str]]) -> MathGridState:
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return state


def test_is_a_game() -> None:
    assert isinstance(MathGridGame(LEVEL), Game)


def test_initial_state_fields() -> None:
    state = MathGridGame(LEVEL).initial_state()
    assert isinstance(state, MathGridState)
    assert state.numbers == (1, 2, 3, 4)
    assert state.rows == ((1, 2, 4, -2), (1, 2, 3, 7), (4, 3, 2, -2))
    assert state.ops == EMPTY_OPS


def test_state_is_frozen_hashable_and_compared_by_value() -> None:
    a = MathGridGame(LEVEL).initial_state()
    b = MathGridGame(LEVEL).initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(AttributeError):
        a.numbers = (4, 3, 2, 1)  # type: ignore[misc]


def test_blank_lines_around_and_trailing_newline_are_ignored() -> None:
    plain = MathGridGame(LEVEL).initial_state()
    assert MathGridGame("\n\n" + LEVEL + "\n\n").initial_state() == plain


def test_zero_and_extreme_targets_are_allowed() -> None:
    text = "4 3 2 1\n1 2 3 0\n1 2 3 99\n1 2 3 -99"
    state = MathGridGame(text).initial_state()
    assert [r[3] for r in state.rows] == [0, 99, -99]
    assert MathGridGame(text).serialize(state) == text


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n\n",
        "1 2 3 4\n1 2 3 5\n1 2 3 5",  # three lines
        "1 2 3 4\n1 2 3 5\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # five lines
        "1 2 3 4\n1 2 3 5\n\n1 2 3 5\n1 2 3 5",  # blank line between
        "1 2 3 4\n1 2 3 5\n1 2 3\n1 2 3 5",  # short row
        "1 2 3\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # short number row
        "1 2 3 4 5\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # long number row
        "1 2 3 4\n1 2 3 5 6\n1 2 3 5\n1 2 3 5",  # long puzzle row
        "1 2 3 3\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # duplicate in number row
        "1 2 3 5\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # 5 not allowed in number row
        "0 1 2 3\n1 2 3 5\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 1 3 5\n1 2 3 5\n1 2 3 5",  # a == b
        "1 2 3 4\n1 2 1 5\n1 2 3 5\n1 2 3 5",  # a == c
        "1 2 3 4\n1 2 2 5\n1 2 3 5\n1 2 3 5",  # b == c
        "1 2 3 4\n1 2 5 5\n1 2 3 5\n1 2 3 5",  # c out of range
        "1 2 3 4\n0 2 3 5\n1 2 3 5\n1 2 3 5",  # a out of range
        "1 2 3 4\n1 2 3 -0\n1 2 3 5\n1 2 3 5",  # -0
        "1 2 3 4\n1 2 3 +5\n1 2 3 5\n1 2 3 5",  # +5
        "1 2 3 4\n1 2 3 05\n1 2 3 5\n1 2 3 5",  # leading zero
        "1 2 3 4\n1 2 3 -05\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 100\n1 2 3 5\n1 2 3 5",  # too large
        "1 2 3 4\n1 2 3 -100\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 x\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 \n1 2 3 5\n1 2 3 5",  # empty r cell
        "1 2 3 4\n1 2 3 -\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 ٥\n1 2 3 5\n1 2 3 5",  # Arabic-Indic five
        "1  2 3 4\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # two spaces
        "1 2 3 4 \n1 2 3 5\n1 2 3 5\n1 2 3 5",  # trailing space
        " 1 2 3 4\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # leading space
        "1\t2 3 4\n1 2 3 5\n1 2 3 5\n1 2 3 5",  # tab
        "1 2 3 4\n1,2 3 5\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 5.0\n1 2 3 5\n1 2 3 5",
    ],
)
def test_invalid_levels_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        MathGridGame(text)


def test_deserialize_invalid_raises_value_error() -> None:
    game = MathGridGame(LEVEL)
    for bad in ["", "1 2 3 4", "1 2 3 4\n1 1 2 3\n1 2 3 4\n1 2 3 4"]:
        with pytest.raises(ValueError):
            game.deserialize(bad)


@pytest.mark.parametrize(
    ("a", "b", "c", "op1", "op2", "expected"),
    [
        (1, 2, 4, "*", "-", -2),
        (1, 2, 3, "+", "*", 7),
        (4, 3, 2, "-", "*", -2),
        (1, 2, 3, "+", "+", 6),
        (1, 2, 3, "+", "-", 0),
        (1, 2, 3, "-", "+", 2),
        (1, 2, 3, "-", "-", -4),
        (1, 2, 3, "-", "*", -5),
        (1, 2, 3, "*", "+", 5),
        (1, 2, 3, "*", "-", -1),
        (1, 2, 3, "*", "*", 6),
        (4, 3, 2, "-", "-", -1),
        (4, 3, 2, "+", "-", 5),
        (4, 3, 2, "*", "*", 24),
        (4, 3, 2, "*", "-", 10),
    ],
)
def test_evaluate_row_examples(
    a: int, b: int, c: int, op1: str, op2: str, expected: int
) -> None:
    assert evaluate_row(a, b, c, op1, op2) == expected


def test_evaluate_row_matches_oracle_everywhere() -> None:
    for a, b, c in itertools.permutations((1, 2, 3, 4), 3):
        for op1, op2 in PAIRS:
            assert evaluate_row(a, b, c, op1, op2) == evaluate(a, b, c, op1, op2)


def test_legal_moves_all_empty() -> None:
    moves = MathGridGame(LEVEL).legal_moves(MathGridGame(LEVEL).initial_state())
    expected = [(r, s, o) for r in range(3) for s in range(2) for o in "+-*"]
    assert len(moves) == 18
    assert moves == expected


def test_legal_moves_exclude_current_operator_and_keep_order() -> None:
    game = MathGridGame(LEVEL)
    state = play(game, [(0, 0, "+"), (1, 1, "*")])
    moves = game.legal_moves(state)
    # 6 cells x 3 ops = 18; each of the two filled cells drops one op, so 16
    assert len(moves) == 16


def test_legal_moves_all_filled_is_twelve() -> None:
    game = MathGridGame(LEVEL)
    moves = [(r, s, "+") for r in range(3) for s in range(2)]
    state = play(game, moves)
    legal = game.legal_moves(state)
    assert len(legal) == 12
    assert legal == [(r, s, o) for r in range(3) for s in range(2) for o in "-*"]


def test_legal_moves_order_with_mixed_fill() -> None:
    game = MathGridGame(LEVEL)
    state = play(game, [(0, 0, "-"), (0, 1, "*")])
    legal = game.legal_moves(state)
    assert legal[:6] == [(0, 0, "+"), (0, 0, "*"), (0, 1, "+"), (0, 1, "-"), (1, 0, "+"), (1, 0, "-")]
    assert (0, 0, "-") not in legal and (0, 1, "*") not in legal


def test_apply_sets_operator_and_keeps_old_state() -> None:
    game = MathGridGame(LEVEL)
    start = game.initial_state()
    after = game.apply(start, (1, 0, "*"))
    assert after is not start
    assert after.ops == (("", ""), ("*", ""), ("", ""))
    assert start.ops == EMPTY_OPS
    assert after.rows == start.rows and after.numbers == start.numbers


def test_apply_replaces_existing_operator() -> None:
    game = MathGridGame(LEVEL)
    state = play(game, [(2, 1, "+"), (2, 1, "-")])
    assert state.ops == (("", ""), ("", ""), ("", "-"))
    state = game.apply(state, (2, 1, "*"))
    assert state.ops[2] == ("", "*")


def test_apply_each_slot() -> None:
    game = MathGridGame(LEVEL)
    state = play(game, [(0, 0, "+"), (0, 1, "-"), (1, 0, "*"), (1, 1, "+"), (2, 0, "-"), (2, 1, "*")])
    assert state.ops == (("+", "-"), ("*", "+"), ("-", "*"))


@pytest.mark.parametrize(
    "move",
    [
        (3, 0, "+"),
        (-1, 0, "+"),
        (0, 2, "+"),
        (0, -1, "+"),
        (0, 0, "/"),
        (0, 0, ""),
        (0, 0, "x"),
        (0, 0),
        (0, 0, "+", 1),
        (),
        None,
        "0 0 +",
        ["0", "0", "+"],
        [0, 0, "+"],
        1,
        (0, 0, None),
        ("0", 0, "+"),
        (0, "0", "+"),
        (0.0, 0, "+"),
        (0, 0, 1),
    ],
)
def test_illegal_moves_raise(move: Any) -> None:
    game = MathGridGame(LEVEL)
    with pytest.raises(IllegalMoveError):
        game.apply(game.initial_state(), move)


def test_setting_the_same_operator_is_illegal() -> None:
    game = MathGridGame(LEVEL)
    state = game.apply(game.initial_state(), (1, 1, "-"))
    with pytest.raises(IllegalMoveError):
        game.apply(state, (1, 1, "-"))


def test_is_won_needs_all_cells_filled_and_correct() -> None:
    game = MathGridGame(LEVEL)
    assert not game.is_won(game.initial_state())
    full = [(0, 0, "*"), (0, 1, "-"), (1, 0, "+"), (1, 1, "*"), (2, 0, "-"), (2, 1, "*")]
    state = game.initial_state()
    for i, move in enumerate(full):
        assert not game.is_won(state), i
        state = game.apply(state, move)
    assert game.is_won(state)


def test_is_won_false_with_one_wrong_row() -> None:
    game = MathGridGame(LEVEL)
    wrong = [(0, 0, "*"), (0, 1, "-"), (1, 0, "+"), (1, 1, "*"), (2, 0, "-"), (2, 1, "+")]
    assert not game.is_won(play(game, wrong))


def test_is_won_false_when_one_cell_missing() -> None:
    game = MathGridGame(LEVEL)
    partial = [(0, 0, "*"), (0, 1, "-"), (1, 0, "+"), (1, 1, "*"), (2, 0, "-")]
    assert not game.is_won(play(game, partial))


def test_is_won_accepts_alternative_pairs() -> None:
    # 1 2 3 -> target 0: only + then - works; 4 3 2 -> target 5: "+","-" works
    game = MathGridGame("1 2 3 4\n1 2 3 0\n4 3 2 5\n1 2 3 6")
    state = play(
        game,
        [(0, 0, "+"), (0, 1, "-"), (1, 0, "+"), (1, 1, "-"), (2, 0, "+"), (2, 1, "+")],
    )
    assert game.is_won(state)


def test_clear_cell_means_not_won_even_if_values_match_by_chance() -> None:
    game = MathGridGame("1 2 3 4\n1 2 3 6\n1 2 3 6\n1 2 3 6")
    state = play(game, [(0, 0, "+"), (0, 1, "+"), (1, 0, "+"), (1, 1, "+")])
    assert not game.is_won(state)
    state = play(
        game,
        [(0, 0, "+"), (0, 1, "+"), (1, 0, "+"), (1, 1, "+"), (2, 0, "+"), (2, 1, "+")],
    )
    assert game.is_won(state)


def test_serialize_round_trips_and_ignores_ops() -> None:
    game = MathGridGame(LEVEL)
    assert game.serialize(game.initial_state()) == LEVEL
    assert game.deserialize(LEVEL) == game.initial_state()
    filled = game.apply(game.initial_state(), (0, 0, "+"))
    assert game.serialize(filled) == LEVEL


@pytest.mark.parametrize(
    "text",
    [
        "4 3 2 1\n1 2 3 -7\n2 3 4 24\n3 4 1 0",
        "1 2 3 4\n4 3 2 -99\n1 4 3 99\n2 1 4 -1",
    ],
)
def test_serialize_round_trip_exact(text: str) -> None:
    game = MathGridGame(text)
    assert game.serialize(game.deserialize(text)) == text


def test_is_solvable_examples() -> None:
    assert is_solvable(MathGridGame(LEVEL).initial_state())
    bad = MathGridGame("1 2 3 4\n1 2 3 99\n1 2 3 7\n1 2 3 7").initial_state()
    assert not is_solvable(bad)
    bad_last = MathGridGame("1 2 3 4\n1 2 3 7\n1 2 3 7\n1 2 3 50").initial_state()
    assert not is_solvable(bad_last)
    bad_mid = MathGridGame("1 2 3 4\n1 2 3 7\n1 2 3 50\n1 2 3 7").initial_state()
    assert not is_solvable(bad_mid)


def test_is_solvable_agrees_with_oracle_for_many_targets() -> None:
    for a, b, c in [(1, 2, 3), (4, 3, 2), (2, 4, 1), (3, 1, 4)]:
        for r in range(-30, 30):
            text = f"1 2 3 4\n{a} {b} {c} {r}\n1 2 3 6\n1 2 3 6"
            state = MathGridGame(text).initial_state()
            assert is_solvable(state) == solvable(text), text
            assert is_solvable(state) == any(
                evaluate(a, b, c, p, q) == r for p, q in PAIRS
            )
