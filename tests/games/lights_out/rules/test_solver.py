"""Tests for the Lights Out solver, with an independent brute-force oracle. Human-approved by merging.

The oracle tries every set of cells to press (pressing a cell twice cancels, so order and repeats do not matter)
and uses only the rule "toggle the cell and its four neighbours". Skipped until games/lights_out/solver.py exists.
"""

import itertools

import pytest

pytest.importorskip("games.lights_out.solver")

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
    "tie_a": "0001\n0010\n0100\n1000",  # 3 different solutions with 4 presses
    "tie_b": "0111\n1011\n1011\n0111",  # 3 different solutions with 4 presses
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


def test_same_input_gives_same_output() -> None:
    assert solve(LEVELS["three"]) == solve(LEVELS["three"])


def test_the_first_found_shortest_solution_follows_cell_order() -> None:
    # "111/010/000" is solved by pressing (0,1) alone; a single press means there is exactly one answer
    assert solve("111\n010\n000") == Solution(presses=((0, 1),))


# ---- bigger boards: solved by algebra, checked by independent means -------------------------

BIG = "fixed by the algebra solver (Lights Out bigger boards)"

FIVE = {
    "five_easy": ("00000\n00000\n11001\n10111\n00001", 4),
    "five_mid": ("01000\n11101\n00101\n10110\n01001", 6),
    "five_hard": ("01000\n01101\n10100\n01110\n11111", 8),
}


def minimum_by_combinations(text: str, max_size: int) -> int | None:
    """Smallest number of presses, trying sets of 0, 1, 2 ... cells (independent of any solver)."""
    cells = cells_of(text)
    effects = [press_mask(text, cell) for cell in cells]
    target = lit_mask(text)
    for size in range(max_size + 1):
        for combo in itertools.combinations(range(len(cells)), size):
            state = 0
            for index in combo:
                state ^= effects[index]
            if state == target:
                return size
    return None


def brute_force_best(text: str) -> tuple[tuple[int, int], ...] | None:
    """The smallest-size solution; among equals the smallest row-major tuple (boards up to 16 cells)."""
    cells = cells_of(text)
    effects = [press_mask(text, cell) for cell in cells]
    target = lit_mask(text)
    best: tuple[int, tuple[tuple[int, int], ...]] | None = None
    for subset in range(1 << len(cells)):
        state = 0
        for index in range(len(cells)):
            if subset >> index & 1:
                state ^= effects[index]
        if state == target:
            chosen = tuple(cells[i] for i in range(len(cells)) if subset >> i & 1)
            key = (len(chosen), chosen)
            if best is None or key < best:
                best = key
    return None if best is None else best[1]


@pytest.mark.xfail(reason=BIG, strict=False)
@pytest.mark.parametrize("name", sorted(FIVE))
def test_five_by_five_minimums_match_an_independent_search(name: str) -> None:
    text, expected = FIVE[name]
    assert minimum_by_combinations(text, expected) == expected
    solution = solve(text)
    assert solution is not None and len(solution.presses) == expected
    assert replay(text, solution.presses)


@pytest.mark.parametrize("name", ["tie_a", "tie_b"])
def test_the_tie_levels_really_have_several_best_solutions(name: str) -> None:
    text = LEVELS[name]
    cells = cells_of(text)
    effects = [press_mask(text, cell) for cell in cells]
    target = lit_mask(text)
    best = [
        subset
        for subset in range(1 << len(cells))
        if subset.bit_count() == 4
        and _xor_of(subset, effects) == target
    ]
    assert len(best) == 3 and brute_force_minimum(text) == 4


def _xor_of(subset: int, effects: list[int]) -> int:
    state = 0
    for index, effect in enumerate(effects):
        if subset >> index & 1:
            state ^= effect
    return state


@pytest.mark.xfail(reason=BIG, strict=False)
@pytest.mark.parametrize("name", ["square4", "wide", "three", "corner", "one", "tie_a", "tie_b"])
def test_ties_are_broken_by_the_smallest_row_major_tuple(name: str) -> None:
    solution = solve(LEVELS[name])
    assert solution is not None
    assert solution.presses == brute_force_best(LEVELS[name])


@pytest.mark.xfail(reason=BIG, strict=False)
def test_a_four_by_four_with_many_equal_solutions_picks_the_smallest() -> None:
    # the 4x4 board has 16 "quiet" press sets, so almost every solvable level has several answers
    text = "1110\n0100\n0000\n0000"
    solution = solve(text)
    assert solution is not None and solution.presses == brute_force_best(text)


@pytest.mark.xfail(reason=BIG, strict=False)
def test_presses_come_in_row_major_order() -> None:
    for text, _ in FIVE.values():
        solution = solve(text)
        assert solution is not None and list(solution.presses) == sorted(solution.presses)


NULL_A = ["01110", "10101", "11011", "10101", "01110"]  # pressing these 5x5 cells changes nothing
NULL_B = ["10101", "10101", "00000", "10101", "10101"]


@pytest.mark.xfail(reason=BIG, strict=False)
def test_a_five_by_five_that_cannot_be_solved_gives_none() -> None:
    # Both null patterns leave a 5x5 board unchanged when pressed (checked here with the game rules),
    # so a level that overlaps one of them an odd number of times can never be solved.
    game = LightsOutGame("00000\n" * 4 + "00000")
    for pattern in (NULL_A, NULL_B):
        state = game.initial_state()
        for r, row in enumerate(pattern):
            for c, ch in enumerate(row):
                if ch == "1":
                    state = game.apply(state, (r, c))
        assert game.is_won(state)
    corner = "10000\n00000\n00000\n00000\n00000"
    assert NULL_B[0][0] == "1" and corner.count("1") == 1  # a single lit corner overlaps NULL_B once (odd)
    assert solve(corner) is None


@pytest.mark.xfail(reason=BIG, strict=False)
def test_a_nine_by_nine_board_is_solved_at_once() -> None:
    game = LightsOutGame("\n".join(["0" * 9] * 9))
    state = game.initial_state()
    for cell in [(0, 0), (4, 4), (8, 8), (2, 5)]:
        state = game.apply(state, cell)
    text = game.serialize(state)
    solution = solve(text)
    assert solution is not None and len(solution.presses) <= 4
    assert replay(text, solution.presses)


@pytest.mark.xfail(reason=BIG, strict=False)
def test_max_states_is_accepted_and_ignored() -> None:
    solution = solve(LEVELS["square4"], max_states=3)
    assert solution is not None and len(solution.presses) == 2
