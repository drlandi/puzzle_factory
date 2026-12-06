"""Tests for the Lights Out solver, with an independent brute-force oracle. Human-approved by merging.

The oracle tries every set of cells to press (pressing a cell twice cancels, so order and repeats do not matter)
and uses only the rule "toggle the cell and its four neighbours". Skipped until games/lights_out/solver.py exists.
"""

import pytest

pytest.importorskip("games.lights_out.solver")

from engine.search import SearchLimitError
from games.lights_out.rules import LightsOutGame
from games.lights_out.solver import Solution, solve

LEVELS = {
    "already_won": "000\n000",
    "one": "111\n010\n000",
    "corner": "110\n000\n000",
    "three": "101\n100\n001",
    "wide": "0110\n1001",
    "square4": "0000\n1000\n1101\n1011",
    "single": "1",
    "line": "110",
}


def cells_of(text: str) -> list[tuple[int, int]]:
    rows = text.strip("\n").split("\n")
    return [(r, c) for r in range(len(rows)) for c in range(len(rows[0]))]


def lit_mask(text: str) -> int:
    rows = text.strip("\n").split("\n")
    mask = 0
    for index, (r, c) in enumerate(cells_of(text)):
        if rows[r][c] == "1":
            mask |= 1 << index
    return mask


def press_mask(text: str, cell: tuple[int, int]) -> int:
    rows = text.strip("\n").split("\n")
    height, width = len(rows), len(rows[0])
    mask = 0
    r, c = cell
    for a, b in [(r, c), (r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]:
        if 0 <= a < height and 0 <= b < width:
            mask |= 1 << (a * width + b)
    return mask


def brute_force_minimum(text: str) -> int | None:
    cells = cells_of(text)
    effects = [press_mask(text, cell) for cell in cells]
    target = lit_mask(text)
    best: int | None = None
    for subset in range(1 << len(cells)):
        state = 0
        for index in range(len(cells)):
            if subset >> index & 1:
                state ^= effects[index]
        if state == target:
            count = subset.bit_count()
            if best is None or count < best:
                best = count
    return best


def replay(text: str, presses: tuple[tuple[int, int], ...]) -> bool:
    game = LightsOutGame(text)
    state = game.initial_state()
    for cell in presses:
        state = game.apply(state, cell)
    return game.is_won(state)


@pytest.mark.parametrize("name", sorted(LEVELS))
def test_solution_wins_and_has_the_minimum_length(name: str) -> None:
    text = LEVELS[name]
    expected = brute_force_minimum(text)
    solution = solve(text)
    assert expected is not None and solution is not None
    assert isinstance(solution, Solution)
    assert len(solution.presses) == expected
    assert replay(text, solution.presses)


def test_known_minimums() -> None:
    assert [len(solve(LEVELS[n]).presses) for n in ("already_won", "one", "corner", "three", "square4")] == [0, 1, 5, 3, 2]  # type: ignore[union-attr]


def test_an_already_won_level_has_no_presses() -> None:
    assert solve("000\n000") == Solution(presses=())


def test_unsolvable_levels_give_none() -> None:
    assert solve("01") is None
    assert brute_force_minimum("01") is None


def test_every_press_is_a_cell_inside_the_grid() -> None:
    solution = solve(LEVELS["wide"])
    assert solution is not None
    assert all(0 <= r < 2 and 0 <= c < 4 for r, c in solution.presses)


def test_solution_is_a_frozen_dataclass_with_a_tuple() -> None:
    solution = solve(LEVELS["one"])
    assert solution is not None and isinstance(solution.presses, tuple)
    with pytest.raises(AttributeError):
        solution.presses = ()  # type: ignore[misc]


def test_invalid_level_raises_value_error() -> None:
    with pytest.raises(ValueError):
        solve("0x1")
    with pytest.raises(ValueError):
        solve("")


def test_search_limit_is_not_hidden() -> None:
    with pytest.raises(SearchLimitError):
        solve("0000\n1000\n1101\n1011", max_states=3)


def test_same_input_gives_same_output() -> None:
    assert solve(LEVELS["three"]) == solve(LEVELS["three"])


def test_the_first_found_shortest_solution_follows_cell_order() -> None:
    # "111/010/000" is solved by pressing (0,1) alone; a single press means there is exactly one answer
    assert solve("111\n010\n000") == Solution(presses=((0, 1),))
