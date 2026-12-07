"""Tests for the sliding puzzle solver. Skipped until games/sliding_puzzle/solver.py exists."""

import random

import pytest

pytest.importorskip("games.sliding_puzzle.solver")

from engine.search import SearchLimitError
from games.sliding_puzzle.rules import SlidingGame
from games.sliding_puzzle.solver import Solution, solve
from tests.games.sliding_puzzle.rules.oracle import distances, goal, minimum_moves, render


def replay(text: str, moves: str) -> bool:
    game = SlidingGame(text)
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return game.is_won(state)


def test_solution_is_a_frozen_dataclass() -> None:
    solution = Solution("UL")
    assert solution.moves == "UL" and solution == Solution("UL")
    with pytest.raises(AttributeError):
        solution.moves = "D"  # type: ignore[misc]


def test_solved_level_needs_no_moves() -> None:
    assert solve("1 2\n3 .") == Solution("")
    assert solve(render(3, 3, goal(3, 3))) == Solution("")


def test_one_move_level() -> None:
    assert solve("1 2\n. 3") == Solution("R")
    assert solve("1 .\n3 2") == Solution("D")


@pytest.mark.parametrize(
    "text",
    [
        "2 1\n3 .",
        "1 2 3\n4 5 6\n8 7 .",
        "1 2 3 4\n5 6 7 8\n9 10 11 12\n13 15 14 .",
        "2 1 3\n4 5 6\n7 8 .",
    ],
)
def test_unsolvable_levels_return_none_without_searching(text: str) -> None:
    # max_states=1 would raise SearchLimitError if the solver searched at all
    assert solve(text, max_states=1) is None


@pytest.mark.parametrize("text", ["", "1 2\n3", "1 2\n3 3", "a b\nc ."])
def test_invalid_levels_raise_value_error(text: str) -> None:
    with pytest.raises(ValueError):
        solve(text)


@pytest.mark.parametrize(("height", "width"), [(2, 2), (2, 3), (3, 2)])
def test_every_solvable_arrangement_is_solved_with_the_true_minimum(
    height: int, width: int
) -> None:
    table = distances(height, width)
    for tiles, minimum in table.items():
        text = render(height, width, tiles)
        solution = solve(text)
        assert solution is not None
        assert len(solution.moves) == minimum, text
        assert set(solution.moves) <= set("UDLR")
        assert replay(text, solution.moves), text


def test_sampled_two_by_four_boards_match_the_oracle() -> None:
    table = distances(2, 4)
    rng = random.Random(3)
    for tiles in rng.sample(sorted(table), 25):
        text = render(2, 4, tiles)
        solution = solve(text)
        assert (
            solution is not None
            and len(solution.moves) == table[tiles]
            and replay(text, solution.moves)
        )


def test_random_three_by_three_boards_match_the_oracle() -> None:
    table = distances(3, 3)
    rng = random.Random(7)
    for tiles in rng.sample(sorted(table), 40):
        text = render(3, 3, tiles)
        solution = solve(text)
        assert solution is not None
        assert len(solution.moves) == table[tiles]
        assert replay(text, solution.moves)


def test_the_hardest_three_by_three_boards() -> None:
    table = distances(3, 3)
    hardest = [t for t, d in table.items() if d == 31]
    assert hardest
    for tiles in hardest[:3]:
        text = render(3, 3, tiles)
        solution = solve(text)
        assert solution is not None and len(solution.moves) == 31 and replay(text, solution.moves)


def test_known_levels_of_the_pack() -> None:
    assert minimum_moves("6 4 7\n8 5 .\n3 2 1") == 31
    solution = solve("6 4 7\n8 5 .\n3 2 1")
    assert solution is not None and len(solution.moves) == 31


def test_search_limit_is_not_hidden() -> None:
    with pytest.raises(SearchLimitError):
        solve("6 4 7\n8 5 .\n3 2 1", max_states=50)


def test_default_limit_is_enough_for_the_hardest_three_by_three() -> None:
    assert solve("6 4 7\n8 5 .\n3 2 1") is not None


def test_a_scrambled_four_by_four_close_to_the_goal_is_solved() -> None:
    text = "1 2 3 4\n5 6 7 8\n9 10 11 12\n13 . 14 15"
    solution = solve(text)
    assert solution == Solution("RR") or (solution is not None and len(solution.moves) == 2)
    assert solution is not None and replay(text, solution.moves)
