"""Tests for the math grid solver. Skipped until games/math_grid/solver.py exists."""

import itertools

import pytest

pytest.importorskip("games.math_grid.solver")

from games.math_grid.rules import MathGridGame
from games.math_grid.solver import Solution, solve
from tests.games.math_grid.rules.oracle import expected_solution, minimum_moves, solvable


def replay(text: str, moves: tuple[tuple[int, int, str], ...]) -> bool:
    game = MathGridGame(text)
    state = game.initial_state()
    for move in moves:
        state = game.apply(state, move)
    return game.is_won(state)


def test_solution_is_a_frozen_dataclass() -> None:
    solution = Solution(((0, 0, "+"),))
    assert solution.moves == ((0, 0, "+"),) and solution == Solution(((0, 0, "+"),))
    with pytest.raises(AttributeError):
        solution.moves = ()  # type: ignore[misc]


def test_first_level_style_solution_is_exact() -> None:
    text = "1 2 3 4\n1 2 4 -2\n1 2 3 7\n4 3 2 -2"
    solution = solve(text)
    assert solution is not None
    assert solution.moves == (
        (0, 0, "*"),
        (0, 1, "-"),
        (1, 0, "+"),
        (1, 1, "*"),
        (2, 0, "-"),
        (2, 1, "*"),
    )
    assert replay(text, solution.moves)


def test_tie_rule_picks_first_pair_in_order() -> None:
    # 1 2 3 with target 6: "+","+" and "*","*" both work; "+","+" is first
    text = "1 2 3 4\n1 2 3 6\n1 2 3 6\n1 2 3 6"
    solution = solve(text)
    assert solution is not None
    assert solution.moves == tuple((r, s, "+") for r in range(3) for s in range(2))
    text2 = "1 2 3 4\n1 3 2 5\n2 1 3 5\n3 2 1 5"
    solution2 = solve(text2)
    assert solution2 is not None
    assert list(solution2.moves) == expected_solution(text2)


def test_tie_rule_prefers_earlier_first_operator_over_later() -> None:
    # 2 1 3: 2+1*3=5 and 2*1+3=5 (first is "+","*"); -1 is "-","*" and "*","-";
    # 6 is "+","+" and "*","*"
    text = "1 2 3 4\n2 1 3 5\n2 1 3 -1\n2 1 3 6"
    solution = solve(text)
    assert solution is not None
    assert solution.moves[:2] == ((0, 0, "+"), (0, 1, "*"))
    assert solution.moves[2:4] == ((1, 0, "-"), (1, 1, "*"))
    assert solution.moves[4:] == ((2, 0, "+"), (2, 1, "+"))


def test_solution_always_has_six_moves_and_wins() -> None:
    texts = [
        "1 2 3 4\n1 2 3 7\n2 3 4 10\n4 3 1 2",
        "4 3 2 1\n1 2 3 6\n1 2 3 6\n1 2 3 6",
    ]
    for text in texts:
        solution = solve(text)
        assert solution is not None
        assert len(solution.moves) == 6
        assert replay(text, solution.moves)
        assert minimum_moves(text) == 6


def test_unsolvable_returns_none_without_searching() -> None:
    assert solve("1 2 3 4\n1 2 3 99\n1 2 3 7\n1 2 3 7", max_states=1) is None
    assert solve("1 2 3 4\n1 2 3 7\n1 2 3 99\n1 2 3 7", max_states=1) is None
    assert solve("1 2 3 4\n1 2 3 7\n1 2 3 7\n1 2 3 -99") is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        "1 2 3 4",
        "1 2 3 4\n1 1 3 5\n1 2 3 5\n1 2 3 5",
        "1 2 3 3\n1 2 3 5\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 -0\n1 2 3 5\n1 2 3 5",
        "1 2 3 4\n1 2 3 100\n1 2 3 5\n1 2 3 5",
    ],
)
def test_invalid_levels_raise_value_error(text: str) -> None:
    with pytest.raises(ValueError):
        solve(text)


def test_max_states_is_ignored() -> None:
    text = "1 2 3 4\n1 2 3 6\n1 2 3 6\n1 2 3 6"
    assert solve(text, max_states=1) == solve(text)
    assert solve(text, max_states=0) == solve(text)


def test_every_row_triple_with_every_reachable_target_matches_oracle() -> None:
    perms = list(itertools.permutations((1, 2, 3, 4), 3))
    for a, b, c in perms:
        for r in range(-24, 25, 3):
            text = f"1 2 3 4\n{a} {b} {c} {r}\n1 2 3 6\n1 2 3 6"
            solution = solve(text)
            if solvable(text):
                assert solution is not None, text
                assert list(solution.moves) == expected_solution(text), text
                assert replay(text, solution.moves), text
            else:
                assert solution is None, text


def test_all_targets_for_one_row_cover_both_outcomes() -> None:
    reachable = 0
    unreachable = 0
    for r in range(-99, 100):
        text = f"4 3 2 1\n2 3 4 {r}\n1 2 3 6\n1 2 3 6"
        if solvable(text):
            reachable += 1
            assert solve(text) is not None
        else:
            unreachable += 1
            assert solve(text) is None
    assert reachable > 0 and unreachable > 0
