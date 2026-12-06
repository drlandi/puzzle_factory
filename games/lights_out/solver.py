from dataclasses import dataclass
from itertools import combinations

from games.lights_out.rules import LightsOutGame


@dataclass(frozen=True)
class Solution:
    presses: tuple[tuple[int, int], ...]


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    """
    Finds the shortest sequence of presses to solve the level using Gaussian elimination
    over GF(2). max_states is ignored.
    """
    game = LightsOutGame(level_text)
    state = game.initial_state()
    h, w = state.height, state.width
    n = h * w
    cells = [(r, c) for r in range(h) for c in range(w)]

    # Build system: Ax = b. A is n x n (columns are moves, rows are cells).
    # matrix[i] is the i-th column of A as a bitmask (representing the effect on all rows).
    matrix = []
    for r, c in cells:
        col_mask = 0
        for dr, dc in [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                col_mask |= 1 << (nr * w + nc)
        matrix.append(col_mask)

    target = 0
    for r, c in state.lit:
        target |= 1 << (r * w + c)

    # Gaussian elimination (A|b)
    pivot_cols: list[int] = []
    pivot_row_for_col: dict[int, int] = {}

    # Store matrix rows as bits for easier row operations
    rows = [0] * n
    for col in range(n):
        for row_idx in range(n):
            if (matrix[col] >> row_idx) & 1:
                rows[row_idx] |= (1 << col)

    aug = [(rows[i] << 1) | ((target >> i) & 1) for i in range(n)]

    p = 0
    for j in range(n):
        for i in range(p, n):
            if (aug[i] >> (j + 1)) & 1:
                aug[p], aug[i] = aug[i], aug[p]
                break
        else:
            continue

        for i in range(n):
            if i != p and (aug[i] >> (j + 1)) & 1:
                aug[i] ^= aug[p]

        pivot_cols.append(j)
        pivot_row_for_col[j] = p
        p += 1

    for i in range(p, n):
        if aug[i] & 1:
            return None

    # Particular solution
    sol = 0
    for j in pivot_cols:
        if aug[pivot_row_for_col[j]] & 1:
            sol |= (1 << j)

    # Null space
    null_basis = []
    for j in range(n):
        if j not in pivot_row_for_col:
            vec = (1 << j)
            for pj in pivot_cols:
                if (aug[pivot_row_for_col[pj]] >> (j + 1)) & 1:
                    vec |= (1 << pj)
            null_basis.append(vec)

    def cells_of_solution(mask: int) -> tuple[tuple[int, int], ...]:
        return tuple(cells[i] for i in range(n) if (mask >> i) & 1)

    best = cells_of_solution(sol)

    for r in range(1, len(null_basis) + 1):
        for combo in combinations(null_basis, r):
            candidate = sol
            for vec in combo:
                candidate ^= vec
            chosen = cells_of_solution(candidate)
            # fewest presses first; among equals the smallest row-major tuple (not the smallest integer)
            if (len(chosen), chosen) < (len(best), best):
                best = chosen

    return Solution(presses=best)
