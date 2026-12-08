"""Tests for the Latin square rules. Skipped until games/latin_square/rules.py exists."""

import random
from typing import Any

import pytest

pytest.importorskip("games.latin_square.rules")

from engine.base import Game, IllegalMoveError
from games.latin_square.rules import LatinGame, LatinState, conflicts, count_solutions
from tests.games.latin_square.rules.oracle import (
    all_solutions,
    conflict_set,
    is_full_valid,
    parse,
    render,
    solution_count,
)

LEVEL = "1...\n..3.\n.4..\n...2"
SOLVED = "1234\n3412\n2143\n4321"


def state_from(cells: tuple[int, ...], givens: tuple[int, ...] | None = None) -> LatinState:
    return LatinState(givens if givens is not None else (0,) * 16, cells)


def test_is_a_game() -> None:
    assert isinstance(LatinGame(LEVEL), Game)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n\n",
        "1...\n..3.\n.4..",  # three rows
        "1...\n..3.\n.4..\n...2\n....",  # five rows
        "1...\n..3.\n.4..\n...",  # short row
        "1...\n..3.\n.4..\n...22",  # long row
        "1...\n..3.\n\n.4..\n...2",  # blank between rows
        "1...\n..3.\n.4..\n...2 ",  # trailing space
        " 1...\n..3.\n.4..\n...2",  # leading space
        "1 ..\n..3.\n.4..\n...2",  # inner space
        "1...\n..3.\n.4..\n...5",  # digit too large
        "1...\n..3.\n.4..\n...0",  # zero
        "1...\n..3.\n.4..\n...x",  # letter
        "1...\n..3.\n.4..\n..\t2",  # tab
        "1...\n..3.\n.4..\n...-",  # dash
        "1,..\n..3.\n.4..\n...2",
        "١...\n..3.\n.4..\n...2",  # Arabic-Indic one
        "1...\r\n..3.\r\n.4..\r\n...2",  # carriage returns
    ],
)
def test_invalid_levels_are_refused(text: str) -> None:
    with pytest.raises(ValueError):
        LatinGame(text)


def test_blank_edge_lines_and_trailing_newline_are_ignored() -> None:
    base = LatinGame(LEVEL).initial_state()
    assert LatinGame("\n\n" + LEVEL + "\n\n").initial_state() == base
    assert LatinGame(LEVEL + "\n").initial_state() == base


def test_inconsistent_and_unsolvable_levels_are_accepted_by_the_parser() -> None:
    LatinGame("11..\n....\n....\n....")
    LatinGame("....\n....\n....\n....")
    LatinGame(SOLVED)


def test_initial_state_fields() -> None:
    state = LatinGame(LEVEL).initial_state()
    assert isinstance(state, LatinState)
    expected = (1, 0, 0, 0, 0, 0, 3, 0, 0, 4, 0, 0, 0, 0, 0, 2)
    assert state.givens == expected and state.cells == expected


def test_state_is_frozen_hashable_and_compared_by_value() -> None:
    a = LatinGame(LEVEL).initial_state()
    b = LatinGame(LEVEL).initial_state()
    assert a == b and hash(a) == hash(b) and len({a, b}) == 1
    with pytest.raises(AttributeError):
        a.cells = (0,) * 16  # type: ignore[misc]


def test_legal_moves_on_a_mostly_filled_board() -> None:
    game = LatinGame("123.\n3412\n2143\n4321")
    assert game.legal_moves(game.initial_state()) == [(3, 1), (3, 2), (3, 3), (3, 4)]


def test_legal_moves_order_and_count_on_an_empty_board() -> None:
    game = LatinGame("....\n....\n....\n....")
    moves = game.legal_moves(game.initial_state())
    assert len(moves) == 64
    assert moves == sorted(moves)
    assert moves[:5] == [(0, 1), (0, 2), (0, 3), (0, 4), (1, 1)]
    assert moves[-1] == (15, 4)


def test_legal_moves_skip_givens_and_current_value() -> None:
    game = LatinGame(LEVEL)
    state = game.apply(game.initial_state(), (1, 2))
    moves = game.legal_moves(state)
    assert all(i not in (0, 6, 9, 15) for i, _ in moves)
    assert (1, 2) not in moves
    assert (1, 1) in moves and (1, 3) in moves and (1, 4) in moves
    assert len(moves) == 12 * 4 - 1
    assert moves == sorted(moves)


def test_no_legal_moves_when_everything_is_given() -> None:
    game = LatinGame(SOLVED)
    assert game.legal_moves(game.initial_state()) == []


def test_apply_writes_only_the_target_cell() -> None:
    game = LatinGame(LEVEL)
    start = game.initial_state()
    after = game.apply(start, (5, 4))
    expected = list(start.cells)
    expected[5] = 4
    assert after.cells == tuple(expected)
    assert after.givens == start.givens
    assert start.cells[5] == 0
    assert after is not start


def test_overwriting_a_player_cell_is_legal() -> None:
    game = LatinGame(LEVEL)
    state = game.apply(game.initial_state(), (5, 4))
    state = game.apply(state, (5, 2))
    assert state.cells[5] == 2


def test_mistakes_are_allowed() -> None:
    game = LatinGame(LEVEL)
    state = game.apply(game.initial_state(), (1, 1))  # duplicate of the given 1 in row 0
    assert state.cells[1] == 1
    assert conflicts(state) == frozenset({0, 1})


@pytest.mark.parametrize(
    "move",
    [
        (0, 2),  # given cell
        (0, 1),  # given cell, same value
        (6, 1),  # given cell
        (15, 4),
        (1, 0),  # value too small
        (1, 5),  # value too large
        (-1, 1),
        (16, 1),
        (100, 1),
        (1, -1),
        (True, 1),
        (1, True),
        (1.0, 1),
        (1, 1.0),
        ("1", 1),
        (1, "1"),
        (1,),
        (1, 1, 1),
        (),
        [1, 1],
        None,
        1,
        "11",
        b"11",
        {1: 1},
    ],
)
def test_illegal_moves_raise(move: Any) -> None:
    game = LatinGame(LEVEL)
    with pytest.raises(IllegalMoveError):
        game.apply(game.initial_state(), move)


def test_writing_the_same_value_is_illegal() -> None:
    game = LatinGame(LEVEL)
    state = game.apply(game.initial_state(), (1, 3))
    with pytest.raises(IllegalMoveError):
        game.apply(state, (1, 3))


def test_every_listed_legal_move_applies_and_others_do_not() -> None:
    game = LatinGame("1...\n..3.\n.4..\n...2")
    state = game.apply(game.initial_state(), (2, 4))
    legal = set(game.legal_moves(state))
    for index in range(-1, 17):
        for value in range(6):
            if (index, value) in legal:
                game.apply(state, (index, value))
            else:
                with pytest.raises(IllegalMoveError):
                    game.apply(state, (index, value))


def test_is_won_requires_a_full_valid_grid() -> None:
    game = LatinGame(SOLVED)
    assert game.is_won(game.initial_state())
    assert not game.is_won(LatinGame(LEVEL).initial_state())
    assert not game.is_won(LatinGame("123.\n3412\n2143\n4321").initial_state())
    # full but with a row/column clash
    assert not game.is_won(LatinGame("1234\n3412\n2143\n4311").initial_state())
    assert not game.is_won(LatinGame("1111\n2222\n3333\n4444").initial_state())
    # rows are fine but a column repeats
    assert not game.is_won(LatinGame("1234\n1234\n1234\n1234").initial_state())
    # columns are fine but a row repeats
    assert not game.is_won(LatinGame("1111\n2222\n3333\n4444").initial_state())


def test_is_won_matches_the_oracle_on_random_grids() -> None:
    rng = random.Random(11)
    game = LatinGame("....\n....\n....\n....")
    valid = all_solutions((0,) * 16)
    assert len(valid) == 576
    for grid in rng.sample(valid, 30):
        assert game.is_won(game.deserialize(render(grid)))
    for _ in range(200):
        cells = tuple(rng.randint(0, 4) for _ in range(16))
        state = game.deserialize(render(cells))
        assert game.is_won(state) == is_full_valid(cells)
    # one swap away from a valid grid
    for grid in rng.sample(valid, 30):
        cells = list(grid)
        i, j = rng.sample(range(16), 2)
        cells[i], cells[j] = cells[j], cells[i]
        t = tuple(cells)
        assert game.is_won(game.deserialize(render(t))) == is_full_valid(t)


def test_winning_by_playing_the_solution() -> None:
    game = LatinGame("123.\n3412\n2143\n432.")
    state = game.initial_state()
    assert not game.is_won(state)
    state = game.apply(state, (3, 4))
    assert not game.is_won(state)
    state = game.apply(state, (15, 1))
    assert game.is_won(state)


def test_conflicts_basic() -> None:
    assert conflicts(LatinGame(SOLVED).initial_state()) == frozenset()
    assert conflicts(LatinGame(LEVEL).initial_state()) == frozenset()
    state = LatinGame("11..\n....\n....\n....").initial_state()
    assert conflicts(state) == frozenset({0, 1})
    state = LatinGame("1...\n....\n1...\n....").initial_state()
    assert conflicts(state) == frozenset({0, 8})
    state = LatinGame("1...\n.1..\n....\n....").initial_state()
    assert conflicts(state) == frozenset()  # different row and column


def test_conflicts_ignore_empty_cells_and_include_all_clashing_cells() -> None:
    state = LatinGame("1.1.\n....\n1...\n....").initial_state()
    assert conflicts(state) == frozenset({0, 2, 8})
    state = LatinGame("2222\n....\n....\n....").initial_state()
    assert conflicts(state) == frozenset({0, 1, 2, 3})
    state = LatinGame("12..\n21..\n....\n....").initial_state()
    assert conflicts(state) == frozenset()
    state = LatinGame("1...\n1...\n1...\n1...").initial_state()
    assert conflicts(state) == frozenset({0, 4, 8, 12})


def test_conflicts_type_and_matches_oracle_on_random_grids() -> None:
    rng = random.Random(5)
    game = LatinGame("....\n....\n....\n....")
    for _ in range(300):
        cells = tuple(rng.choice((0, 0, 1, 2, 3, 4)) for _ in range(16))
        result = conflicts(game.deserialize(render(cells)))
        assert isinstance(result, frozenset)
        assert result == conflict_set(cells)


def test_conflicts_uses_cells_not_givens() -> None:
    state = state_from((1, 1) + (0,) * 14, (1,) + (0,) * 15)
    assert conflicts(state) == frozenset({0, 1})
    state = state_from((0,) * 16, (1, 1) + (0,) * 14)
    assert conflicts(state) == frozenset()


def test_serialize_format() -> None:
    game = LatinGame(LEVEL)
    state = game.initial_state()
    assert game.serialize(state) == LEVEL
    state = game.apply(state, (1, 2))
    assert game.serialize(state) == "12..\n..3.\n.4..\n...2"
    assert not game.serialize(state).endswith("\n")


def test_serialize_deserialize_round_trip_for_levels() -> None:
    game = LatinGame(LEVEL)
    for text in [LEVEL, SOLVED, "....\n....\n....\n....", "1111\n2222\n3333\n4444"]:
        assert game.serialize(game.deserialize(text)) == text


def test_deserialize_makes_every_digit_a_given() -> None:
    state = LatinGame(LEVEL).deserialize("12..\n..3.\n.4..\n...2")
    assert state.givens == (1, 2, 0, 0, 0, 0, 3, 0, 0, 4, 0, 0, 0, 0, 0, 2)
    assert state.cells == state.givens


def test_round_trip_of_state_holds_only_for_all_given_states() -> None:
    game = LatinGame(LEVEL)
    played = game.apply(game.initial_state(), (1, 2))
    assert game.deserialize(game.serialize(played)) != played
    assert game.deserialize(game.serialize(game.initial_state())) == game.initial_state()


def test_deserialize_accepts_trailing_newline_and_rejects_invalid() -> None:
    game = LatinGame(LEVEL)
    assert game.deserialize(LEVEL + "\n") == game.initial_state()
    for bad in ["", "1...\n..3.\n.4..", "1...\n..3.\n.4..\n...5", "1...\n\n..3.\n.4..\n...2"]:
        with pytest.raises(ValueError):
            game.deserialize(bad)


def test_count_solutions_basic() -> None:
    assert count_solutions(SOLVED) == 1
    assert count_solutions("123.\n3412\n2143\n4321") == 1
    assert count_solutions("11..\n....\n....\n....") == 0
    assert count_solutions("12..\n21..\n....\n....") == 0
    assert count_solutions("1234\n3412\n2143\n4311") == 0


def test_count_solutions_limit() -> None:
    empty = "....\n....\n....\n...."
    assert count_solutions(empty) == 2
    assert count_solutions(empty, limit=2) == 2
    assert count_solutions(empty, 1) == 1
    assert count_solutions(empty, 5) == 5
    assert count_solutions(empty, limit=1000) == 576
    assert count_solutions("1...\n....\n....\n....", limit=1000) == 576 // 4


def test_count_solutions_default_limit_is_two() -> None:
    assert count_solutions("12..\n....\n....\n....") == 2


@pytest.mark.parametrize("text", ["", "1...\n..3.\n.4..", "1...\n..3.\n.4..\n...5", "x"])
def test_count_solutions_rejects_invalid_text(text: str) -> None:
    with pytest.raises(ValueError):
        count_solutions(text)


def test_count_solutions_matches_the_oracle_on_random_puzzles() -> None:
    rng = random.Random(21)
    valid = all_solutions((0,) * 16)
    for _ in range(25):
        grid = list(rng.choice(valid))
        for i in rng.sample(range(16), rng.randint(3, 11)):
            grid[i] = 0
        text = render(tuple(grid))
        assert count_solutions(text, limit=10_000) == solution_count(text)
    for _ in range(25):
        cells = tuple(rng.choice((0, 0, 0, 1, 2, 3, 4)) for _ in range(16))
        text = render(cells)
        expected = solution_count(text)
        assert expected is not None
        assert count_solutions(text, limit=10_000) == expected
        assert count_solutions(text, 2) == min(expected, 2)


def test_parse_agrees_with_the_game_constructor() -> None:
    for text in [LEVEL, SOLVED, "1...\n..3.\n.4.."]:
        if parse(text) is None:
            with pytest.raises(ValueError):
                LatinGame(text)
        else:
            assert LatinGame(text).initial_state().cells == parse(text)
