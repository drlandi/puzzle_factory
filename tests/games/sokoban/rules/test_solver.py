"""Sokoban solver tests (the oracle contract). Human-approved by merging.

Skipped until games/sokoban/solver.py and engine/search.py exist.
Optimality is checked independently: a brute force over ALL move strings (using only the rules)
proves that nothing shorter exists, so a solver cannot pass by being merely valid.
"""

from itertools import product

import pytest

pytest.importorskip("games.sokoban.solver")

from engine.search import SearchLimitError
from games.sokoban.rules import SokobanGame
from games.sokoban.solver import Solution, solve

LEVELS = {
    "corridor": ("#####\n#@$.#\n#####", 1),
    "three": ("#######\n#@ $ .#\n#######", 3),
    "far": ("#######\n#     #\n# .$  #\n#     #\n#    @#\n#######", 4),
    "turn": ("######\n#  . #\n# $  #\n#  @ #\n######", 5),
    "two_boxes": ("#######\n#  .  #\n# $@  #\n#  $  #\n#  .  #\n#######", 6),
}
WON = "#####\n#*@ #\n#####"
STUCK = "#####\n#$@.#\n#####"  # the box is in a corner and can never move


def replay(level: str, moves: str) -> tuple[bool, int]:
    """Play the moves with the rules only. Returns (won, number of pushes)."""
    game = SokobanGame(level)
    state = game.initial_state()
    pushes = 0
    for move in moves:
        after = game.apply(state, move)
        pushes += after.boxes != state.boxes
        state = after
    return game.is_won(state), pushes


def exists_solution_of_length(level: str, length: int) -> bool:
    game = SokobanGame(level)
    for moves in product("UDLR", repeat=length):
        state = game.initial_state()
        try:
            for move in moves:
                state = game.apply(state, move)
        except ValueError:
            continue
        if game.is_won(state):
            return True
    return False


@pytest.mark.parametrize("name", list(LEVELS))
def test_solution_is_valid_and_has_the_known_minimum_length(name: str) -> None:
    level, minimum = LEVELS[name]
    solution = solve(level)
    assert isinstance(solution, Solution)
    assert len(solution.moves) == minimum
    assert set(solution.moves) <= set("UDLR")
    won, pushes = replay(level, solution.moves)
    assert won
    assert solution.pushes == pushes


@pytest.mark.parametrize("name", list(LEVELS))
def test_nothing_shorter_exists_by_brute_force(name: str) -> None:
    level, minimum = LEVELS[name]
    for shorter in range(minimum):
        assert not exists_solution_of_length(level, shorter), (name, shorter)


def test_already_won_level_needs_no_moves() -> None:
    assert solve(WON) == Solution(moves="", pushes=0)


def test_unsolvable_level_returns_none() -> None:
    assert solve(STUCK) is None


def test_invalid_level_raises_value_error() -> None:
    with pytest.raises(ValueError):
        solve("#####\n#@ .#\n#####")


def test_limit_raises_search_limit_error() -> None:
    with pytest.raises(SearchLimitError):
        solve(LEVELS["two_boxes"][0], max_states=3)


def test_solver_is_deterministic() -> None:
    level = LEVELS["two_boxes"][0]
    assert solve(level) == solve(level)


def test_solution_is_a_frozen_value() -> None:
    first = solve(LEVELS["corridor"][0])
    assert first == Solution(moves="R", pushes=1)
    assert hash(first) == hash(Solution(moves="R", pushes=1))
