"""Tests for the latin square solver. Skipped until games/latin_square/solver.py exists."""

import random

import pytest

pytest.importorskip("games.latin_square.solver")

from engine.search import SearchLimitError
from games.latin_square.rules import LatinGame
from games.latin_square.solver import Solution, solve
from tests.games.latin_square.rules.oracle import completions, is_solvable, parse, render


def replay(text: str, moves: tuple[tuple[int, int], ...]) -> bool:
    game = LatinGame(text)
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return game.is_won(state)


def test_solution_is_a_frozen_dataclass() -> None:
    solution = Solution(((0, 1),))
    assert solution.moves == ((0, 1),) and solution == Solution(((0, 1),))
    with pytest.raises(AttributeError):
        solution.moves = ()  # type: ignore[misc]


def test_solved_level_needs_no_moves() -> None:
    assert solve("1234\n3412\n2143\n4321") == Solution(())


def test_one_empty_cell() -> None:
    assert solve("1234\n3412\n2143\n432.") == Solution(((15, 1),))
    assert solve(".234\n3412\n2143\n4321") == Solution(((0, 1),))


def test_two_empty_cells_have_both_orders_allowed() -> None:
    solution = solve("12..\n3412\n2143\n4321")
    assert solution is not None
    assert sorted(solution.moves) == [(2, 3), (3, 4)]
    assert replay("12..\n3412\n2143\n4321", solution.moves)


@pytest.mark.parametrize(
    "text",
    [
        "123.\n...4\n....\n....",  # cell 3 has no candidate
        "123.\n.4..\n...4\n....",  # cell 3 dead end via column 3 holding a 4
    ],
)
def test_unsolvable_levels_return_none(text: str) -> None:
    grid = parse(text)
    assert grid is not None
    assert not is_solvable(grid)
    assert solve(text) is None


def test_a_known_unsolvable_level() -> None:
    text = "123.\n...4\n....\n...."
    grid = parse(text)
    assert grid is not None and not is_solvable(grid)
    assert solve(text) is None


@pytest.mark.parametrize(
    "text",
    ["", "123\n....\n....\n....", "1x..\n....\n....\n....", "11..\n....\n....\n...."],
)
def test_invalid_levels_raise_value_error(text: str) -> None:
    with pytest.raises(ValueError):
        solve(text)


def test_random_levels_match_the_oracle() -> None:
    rng = random.Random(17)
    squares = completions((0,) * 16)
    for _ in range(25):
        square = rng.choice(squares)
        grid = tuple(v if rng.random() < 0.6 else 0 for v in square)
        empties = sum(1 for v in grid if v == 0)
        if empties > 8:
            continue
        text = render(grid)
        solution = solve(text)
        assert solution is not None, text
        assert len(solution.moves) == empties
        assert replay(text, solution.moves)
        assert len({i for i, _ in solution.moves}) == empties


def test_random_possibly_unsolvable_levels_agree_with_oracle() -> None:
    rng = random.Random(33)
    checked = 0
    attempts = 0
    while checked < 20 and attempts < 2000:
        attempts += 1
        grid = tuple(
            rng.choice([0, 0, 0, 1, 2, 3, 4]) if rng.random() < 0.55 else 0 for _ in range(16)
        )
        empties = sum(1 for v in grid if v == 0)
        if empties > 9 or empties < 1:
            continue
        text = render(grid)
        if parse(text) is None:
            continue
        checked += 1
        solution = solve(text)
        if is_solvable(grid):
            assert solution is not None and len(solution.moves) == empties
            assert replay(text, solution.moves)
        else:
            assert solution is None
    assert checked == 20


def test_search_limit_is_not_hidden() -> None:
    text = "1...\n..3.\n.4..\n...2"
    with pytest.raises(SearchLimitError):
        solve(text, max_states=3)


def test_default_limit_is_enough_for_nine_empty_cells() -> None:
    grid = completions((0,) * 16)[100]
    cells = list(grid)
    for i in (0, 2, 5, 7, 8, 10, 13, 14, 15):
        cells[i] = 0
    text = render(tuple(cells))
    solution = solve(text)
    assert solution is not None and len(solution.moves) == 9 and replay(text, solution.moves)
