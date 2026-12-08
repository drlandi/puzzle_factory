"""Tests for the latin square rules. Skipped until games/latin_square/rules.py exists."""

import random
from typing import Any

import pytest

pytest.importorskip("games.latin_square.rules")

from engine.base import Game, IllegalMoveError
from games.latin_square.rules import LatinGame, LatinState, candidates
from tests.games.latin_square.rules.oracle import (
    candidates as oracle_candidates,
)
from tests.games.latin_square.rules.oracle import (
    completions,
    is_full_valid,
    legal_moves,
    parse,
    render,
)

SOLVED = "1234\n3412\n2143\n4321"
SAMPLE = "1...\n..3.\n.4..\n...2"


def game_of(text: str) -> LatinGame:
    return LatinGame(text)


def test_is_a_game() -> None:
    assert isinstance(game_of(SAMPLE), Game)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n\n",
        "1...\n..3.\n.4..",  # three rows
        "1...\n..3.\n.4..\n...2\n....",  # five rows
        "1...\n..3.\n.4..\n...",  # short row
        "1....\n..3.\n.4..\n...2",  # long row
        "1...\n..3.\n\n.4..\n...2",  # blank line between rows
        "1 ..\n..3.\n.4..\n...2",  # space
        "1\t..\n..3.\n.4..\n...2",  # tab
        "0...\n....\n....\n....",  # zero
        "5...\n....\n....\n....",  # five
        "a...\n....\n....\n....",  # letter
        "x...\n....\n....\n....",
        "1,..\n....\n....\n....",
        "١...\n....\n....\n....",  # Arabic-Indic digit
        "11..\n....\n....\n....",  # row conflict
        "1...\n1...\n....\n....",  # column conflict
        "1...\n....\n....\n....\n....",  # five rows
        "..2.\n....\n..2.\n....",  # column conflict mid grid
        "4..4\n....\n....\n....",  # row conflict ends
        "....\n....\n....\n3..3",
        ".1..\n....\n....\n.1..",
    ],
)
def test_invalid_levels_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        LatinGame(text)
    with pytest.raises(ValueError):
        game_of(SAMPLE).deserialize(text)


def test_blank_lines_around_and_trailing_newline_are_ignored() -> None:
    expected = LatinGame(SAMPLE).initial_state()
    assert LatinGame("\n\n" + SAMPLE + "\n\n").initial_state() == expected
    assert LatinGame(SAMPLE + "\n").initial_state() == expected
    assert LatinGame("\n" + SAMPLE).initial_state() == expected


def test_unsolvable_but_valid_text_is_accepted() -> None:
    text = "123.\n...4\n....\n...."
    assert parse(text) is not None
    LatinGame(text)


def test_already_full_valid_level_is_valid_text() -> None:
    game = LatinGame(SOLVED)
    assert game.is_won(game.initial_state())
    assert game.legal_moves(game.initial_state()) == []


def test_initial_state_fields() -> None:
    state = LatinGame(SAMPLE).initial_state()
    assert isinstance(state, LatinState)
    assert state.cells == (1, 0, 0, 0, 0, 0, 3, 0, 0, 4, 0, 0, 0, 0, 0, 2)
    assert state.fixed == (
        True, False, False, False,
        False, False, True, False,
        False, True, False, False,
        False, False, False, True,
    )  # fmt: skip
    assert isinstance(state.cells, tuple) and isinstance(state.fixed, tuple)


def test_state_is_frozen_hashable_and_compared_by_value() -> None:
    a = LatinGame(SAMPLE).initial_state()
    b = LatinGame(SAMPLE).initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(AttributeError):
        a.cells = ()  # type: ignore[misc]
    assert a != LatinGame("1...\n..3.\n.4..\n....").initial_state()


def test_legal_moves_order_and_content_on_sample() -> None:
    game = LatinGame(SAMPLE)
    moves = game.legal_moves(game.initial_state())
    grid = parse(SAMPLE)
    assert grid is not None
    assert moves == legal_moves(grid)
    assert moves[0] == (1, 2)  # cell 1: row has 1, column nothing -> 2 first
    assert moves == sorted(moves)


def test_legal_moves_explicit_small_case() -> None:
    game = LatinGame("123.\n....\n....\n....")
    moves = game.legal_moves(game.initial_state())
    # cell 3 may only take 4 (row 0 has 1,2,3)
    assert [m for m in moves if m[0] == 3] == [(3, 4)]
    # cell 4 (row 1, col 0): column 0 has 1 -> 2,3,4
    assert [m for m in moves if m[0] == 4] == [(4, 2), (4, 3), (4, 4)]
    # fixed cells give nothing
    assert all(m[0] not in (0, 1, 2) for m in moves)


def test_legal_moves_equal_oracle_on_random_grids() -> None:
    rng = random.Random(11)
    squares = completions((0,) * 16)
    assert len(squares) == 576
    for _ in range(150):
        square = rng.choice(squares)
        grid = tuple(v if rng.random() < 0.5 else 0 for v in square)
        game = LatinGame(render(grid))
        assert game.legal_moves(game.initial_state()) == legal_moves(grid)


def test_a_dead_end_cell_contributes_no_move() -> None:
    # cell 3 (row 0, col 3): row has 1,2,3; column has 4 -> no candidate
    text = "123.\n...4\n....\n...."
    game = LatinGame(text)
    state = game.initial_state()
    assert candidates(state, 3) == []
    assert all(m[0] != 3 for m in game.legal_moves(state))
    assert game.legal_moves(state) != []


def test_apply_sets_the_cell_and_keeps_the_old_state() -> None:
    game = LatinGame(SAMPLE)
    start = game.initial_state()
    new = game.apply(start, (1, 2))
    assert new is not start
    assert new.cells[1] == 2 and start.cells[1] == 0
    assert new.fixed == start.fixed
    assert sum(1 for v in new.cells if v == 0) == 11


def test_filled_by_player_is_not_fixed() -> None:
    game = LatinGame(SAMPLE)
    new = game.apply(game.initial_state(), (1, 2))
    assert new.fixed[1] is False


def test_every_legal_move_applies_on_every_state_of_a_walk() -> None:
    game = LatinGame("1...\n....\n....\n....")
    rng = random.Random(5)
    state = game.initial_state()
    while True:
        moves = game.legal_moves(state)
        if not moves:
            break
        for move in moves[:10]:
            nxt = game.apply(state, move)
            assert nxt.cells[move[0]] == move[1]
        state = game.apply(state, rng.choice(moves))


@pytest.mark.parametrize(
    "move",
    [
        (0, 2),  # fixed cell
        (0, 1),  # fixed cell, same value
        (2, 1),  # row conflict (1 at cell 0)
        (4, 1),  # column conflict
        (5, 3),  # row conflict with the 3 at cell 6
        (3, 2),  # column conflict with the 2 at cell 15
        (1, 0),  # value too small
        (1, 5),  # value too large
        (1, -1),
        (16, 1),
        (-1, 2),
        (100, 2),
        (True, 2),
        (1, True),
        (1.0, 2),
        (1, 2.0),
        ("1", 2),
        (1, "2"),
        (1,),
        (1, 2, 3),
        (),
        [1, 2],
        "12",
        None,
        1,
        {1: 2},
        b"ab",
    ],
)
def test_illegal_moves_raise(move: Any) -> None:
    game = LatinGame(SAMPLE)
    with pytest.raises(IllegalMoveError):
        game.apply(game.initial_state(), move)


def test_overwriting_a_filled_cell_is_illegal() -> None:
    game = LatinGame(SAMPLE)
    state = game.apply(game.initial_state(), (1, 2))
    for value in (1, 2, 3, 4):
        with pytest.raises(IllegalMoveError):
            game.apply(state, (1, value))


def test_conflicting_move_after_a_move_is_illegal() -> None:
    game = LatinGame("....\n....\n....\n....")
    state = game.apply(game.initial_state(), (0, 1))
    for bad in [(1, 1), (3, 1), (4, 1), (12, 1)]:
        with pytest.raises(IllegalMoveError):
            game.apply(state, bad)
    game.apply(state, (5, 1))  # different row and column is fine


def test_is_won_exactly_when_full() -> None:
    game = LatinGame("1234\n3412\n2143\n432.")
    state = game.initial_state()
    assert not game.is_won(state)
    final = game.apply(state, (15, 1))
    assert game.is_won(final)
    assert not game.is_won(LatinGame(SAMPLE).initial_state())


def test_full_walk_to_a_win_in_exactly_e_moves() -> None:
    rng = random.Random(21)
    squares = completions((0,) * 16)
    for _ in range(10):
        square = rng.choice(squares)
        grid = tuple(v if rng.random() < 0.6 else 0 for v in square)
        empties = sum(1 for v in grid if v == 0)
        game = LatinGame(render(grid))
        state = game.initial_state()
        order = [i for i, v in enumerate(grid) if v == 0]
        rng.shuffle(order)
        for count, i in enumerate(order, start=1):
            state = game.apply(state, (i, square[i]))
            assert game.is_won(state) == (count == empties)
        assert is_full_valid(state.cells)


def test_candidates_helper() -> None:
    state = LatinGame("123.\n....\n....\n....").initial_state()
    assert candidates(state, 3) == [4]
    assert candidates(state, 4) == [2, 3, 4]
    assert candidates(state, 5) == [1, 3, 4]
    assert candidates(state, 0) == []  # fixed
    assert candidates(state, 15) == [1, 2, 3, 4]
    after = LatinGame("123.\n....\n....\n....").apply(state, (3, 4))
    assert candidates(after, 3) == []  # filled


def test_candidates_equal_oracle_for_all_indexes() -> None:
    rng = random.Random(2)
    squares = completions((0,) * 16)
    for _ in range(40):
        square = rng.choice(squares)
        grid = tuple(v if rng.random() < 0.4 else 0 for v in square)
        state = LatinGame(render(grid)).initial_state()
        for i in range(16):
            assert candidates(state, i) == oracle_candidates(grid, i)


@pytest.mark.parametrize("index", [-1, 16, 17, 100, True, False, 1.0, "1", None, (1,), [1]])
def test_candidates_bad_index_raises_value_error(index: Any) -> None:
    state = LatinGame(SAMPLE).initial_state()
    with pytest.raises(ValueError):
        candidates(state, index)


def test_serialize_exact_text() -> None:
    game = LatinGame(SAMPLE)
    assert game.serialize(game.initial_state()) == SAMPLE
    assert game.serialize(game.apply(game.initial_state(), (1, 2))) == "12..\n..3.\n.4..\n...2"
    assert LatinGame(SOLVED).serialize(LatinGame(SOLVED).initial_state()) == SOLVED
    assert not game.serialize(game.initial_state()).endswith("\n")


def test_serialize_deserialize_round_trip_on_text() -> None:
    game = LatinGame(SAMPLE)
    for text in [SAMPLE, SOLVED, "....\n....\n....\n....", "1234\n....\n....\n...."]:
        assert game.serialize(game.deserialize(text)) == text


def test_deserialize_ignores_trailing_newline_and_makes_clues_fixed() -> None:
    game = LatinGame(SAMPLE)
    state = game.deserialize("12..\n..3.\n.4..\n...2\n")
    assert state.cells[1] == 2 and state.fixed[1] is True
    assert game.serialize(state) == "12..\n..3.\n.4..\n...2"


def test_round_trip_equality_only_for_initial_like_states() -> None:
    game = LatinGame(SAMPLE)
    start = game.initial_state()
    assert game.deserialize(game.serialize(start)) == start
    moved = game.apply(start, (1, 2))
    again = game.deserialize(game.serialize(moved))
    assert again != moved  # the cell the player filled is now fixed
    assert again.cells == moved.cells
    assert again.fixed[1] is True and moved.fixed[1] is False


def test_empty_grid_has_64_moves() -> None:
    game = LatinGame("....\n....\n....\n....")
    moves = game.legal_moves(game.initial_state())
    assert len(moves) == 64
    assert moves[:4] == [(0, 1), (0, 2), (0, 3), (0, 4)]
    assert moves[-1] == (15, 4)
