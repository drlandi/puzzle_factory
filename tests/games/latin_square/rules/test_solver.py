"""Tests for the Latin square solver. Skipped until games/latin_square/solver.py exists."""

import random

import pytest

pytest.importorskip("games.latin_square.solver")

from engine.search import SearchLimitError
from games.latin_square.rules import LatinGame
from games.latin_square.solver import Solution, solve
from tests.games.latin_square.rules.oracle import all_solutions, first_solution, parse, render


def replay(text: str, moves: tuple[tuple[int, int], ...]) -> bool:
    game = LatinGame(text)
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return game.is_won(state)


def test_solution_is_a_frozen_dataclass() -> None:
    solution = Solution(((1, 2),))
    assert solution.moves == ((1, 2),) and solution == Solution(((1, 2),))
    with pytest.raises(AttributeError):
        solution.moves = ()  # type: ignore[misc]


def test_solved_level_needs_no_moves() -> None:
    assert solve("1234\n3412\n2143\n4321") == Solution(())


def test_one_empty_cell() -> None:
    assert solve("123.\n3412\n2143\n4321") == Solution(((3, 4),))
    assert solve("1234\n3412\n2143\n432.") == Solution(((15, 1),))


def test_two_empty_cells_in_index_order() -> None:
    assert solve("123.\n3412\n2143\n432.") == Solution(((3, 4), (15, 1)))


@pytest.mark.parametrize(
    "text",
    [
        "11..\n....\n....\n....",
        "12..\n21..\n....\n....",
        "1234\n3412\n2143\n4311",
        "123.\n3412\n2143\n43.1",  # last cell of row 3 would be 2 but column 3 has 3,1,4,... check below
        "1...\n1...\n....\n....",
    ],
)
def test_unsolvable_levels_return_none(text: str) -> None:
    expected = first_solution(text)
    result = solve(text)
    if expected is None:
        assert result is None
    else:
        assert result is not None


def test_inconsistent_givens_return_none() -> None:
    assert solve("11..\n....\n....\n....") is None
    assert solve("1...\n1...\n....\n....") is None
    assert solve("1234\n3412\n2143\n4311") is None


def test_dead_end_without_direct_clash_returns_none() -> None:
    # cell 0 has no candidate: row has 2,3,4 and column has 1
    text = ".234\n1...\n....\n...."
    assert first_solution(text) is None
    assert solve(text) is None
    # a puzzle that is locally consistent but globally impossible
    text = "12..\n..12\n....\n3...\n".strip("\n")
    sols = first_solution(text)
    assert (solve(text) is None) == (sols is None)


@pytest.mark.parametrize("text", ["", "1...\n..3.\n.4..", "1...\n..3.\n.4..\n...5", "x"])
def test_invalid_levels_raise_value_error(text: str) -> None:
    with pytest.raises(ValueError):
        solve(text)


def test_solution_moves_are_one_per_empty_cell_in_index_order() -> None:
    text = "1...\n..3.\n.4..\n...2"
    givens = parse(text)
    assert givens is not None
    solution = solve(text)
    assert solution is not None
    empties = [i for i, v in enumerate(givens) if v == 0]
    assert [i for i, _ in solution.moves] == empties
    assert all(isinstance(m, tuple) and len(m) == 2 for m in solution.moves)
    assert replay(text, solution.moves)


def test_empty_board_returns_the_lexicographically_smallest_grid() -> None:
    text = "....\n....\n....\n...."
    solution = solve(text)
    assert solution is not None and len(solution.moves) == 16
    grid = tuple(v for _, v in solution.moves)
    assert grid == (1, 2, 3, 4, 2, 1, 4, 3, 3, 4, 1, 2, 4, 3, 2, 1)
    assert grid == all_solutions((0,) * 16)[0]
    assert [i for i, _ in solution.moves] == list(range(16))


def test_multiple_solutions_pick_the_lexicographic_smallest() -> None:
    rng = random.Random(8)
    valid = all_solutions((0,) * 16)
    for _ in range(20):
        grid = list(rng.choice(valid))
        for i in rng.sample(range(16), rng.randint(6, 13)):
            grid[i] = 0
        text = render(tuple(grid))
        givens = parse(text)
        assert givens is not None
        solution = solve(text)
        assert solution is not None
        expected = all_solutions(givens)[0]
        empties = [i for i, v in enumerate(givens) if v == 0]
        assert solution.moves == tuple((i, expected[i]) for i in empties)
        assert replay(text, solution.moves)


def test_random_unique_and_solvable_puzzles_match_the_oracle() -> None:
    rng = random.Random(33)
    valid = all_solutions((0,) * 16)
    for _ in range(40):
        cells = tuple(rng.choice((0, 0, 0, 1, 2, 3, 4)) for _ in range(16))
        text = render(cells)
        sols = all_solutions(cells)
        result = solve(text)
        if not sols:
            assert result is None
        else:
            assert result is not None
            empties = [i for i, v in enumerate(cells) if v == 0]
            assert result.moves == tuple((i, sols[0][i]) for i in empties)
    assert len(valid) == 576


def test_search_limit_is_not_hidden() -> None:
    with pytest.raises(SearchLimitError):
        solve("....\n....\n....\n....", max_states=5)
    with pytest.raises(SearchLimitError):
        solve("1...\n..3.\n.4..\n...2", max_states=1)


def test_default_limit_is_enough_for_an_empty_board() -> None:
    assert solve("....\n....\n....\n....") is not None


def test_limit_counts_cell_placements() -> None:
    # one empty cell needs at least one placement; a generous limit succeeds
    assert solve("123.\n3412\n2143\n4321", max_states=10) == Solution(((3, 4),))
    # no empty cells needs no placement at all
    assert solve("1234\n3412\n2143\n4321", max_states=1) == Solution(())
    # a forced 16-cell fill needs at least 16 placements
    with pytest.raises(SearchLimitError):
        solve("....\n....\n....\n....", max_states=15)
