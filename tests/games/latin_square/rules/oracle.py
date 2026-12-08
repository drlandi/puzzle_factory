"""Independent oracle for the latin square tests: plain brute force, no game classes.

A grid is a tuple of 16 ints (0 = empty), row-major. Text is 4 lines of 4 characters.
"""

import itertools

ROW_PERMS = tuple(itertools.permutations((1, 2, 3, 4)))


def parse(text: str) -> tuple[int, ...] | None:
    """Return the 16 cells, or None if the text is not a valid level."""
    lines = text.split("\n")
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    if len(lines) != 4:
        return None
    cells: list[int] = []
    for line in lines:
        if len(line) != 4:
            return None
        for ch in line:
            if ch == ".":
                cells.append(0)
            elif ch in "1234":
                cells.append(int(ch))
            else:
                return None
    grid = tuple(cells)
    if has_conflict(grid):
        return None
    return grid


def has_conflict(grid: tuple[int, ...]) -> bool:
    for r in range(4):
        row = [v for v in grid[r * 4 : r * 4 + 4] if v]
        if len(row) != len(set(row)):
            return True
    for c in range(4):
        col = [v for v in grid[c::4] if v]
        if len(col) != len(set(col)):
            return True
    return False


def render(grid: tuple[int, ...]) -> str:
    return "\n".join(
        "".join("." if v == 0 else str(v) for v in grid[r * 4 : r * 4 + 4]) for r in range(4)
    )


def candidates(grid: tuple[int, ...], index: int) -> list[int]:
    if grid[index] != 0:
        return []
    row, col = divmod(index, 4)
    used = {grid[row * 4 + c] for c in range(4)} | {grid[r * 4 + col] for r in range(4)}
    return [v for v in (1, 2, 3, 4) if v not in used]


def legal_moves(grid: tuple[int, ...]) -> list[tuple[int, int]]:
    return [(i, v) for i in range(16) for v in candidates(grid, i)]


def completions(grid: tuple[int, ...]) -> list[tuple[int, ...]]:
    """All full Latin squares agreeing with the clues of grid (every 0 is free)."""
    result = []
    for r0 in ROW_PERMS:
        if not _agrees(grid, 0, r0):
            continue
        for r1 in ROW_PERMS:
            if not _agrees(grid, 1, r1) or any(a == b for a, b in zip(r0, r1, strict=True)):
                continue
            for r2 in ROW_PERMS:
                if not _agrees(grid, 2, r2):
                    continue
                if any(a == c or b == c for a, b, c in zip(r0, r1, r2, strict=True)):
                    continue
                for r3 in ROW_PERMS:
                    if not _agrees(grid, 3, r3):
                        continue
                    if any(
                        d in (a, b, c) for a, b, c, d in zip(r0, r1, r2, r3, strict=True)
                    ):
                        continue
                    result.append(r0 + r1 + r2 + r3)
    return result


def _agrees(grid: tuple[int, ...], row: int, perm: tuple[int, ...]) -> bool:
    return all(g == 0 or g == p for g, p in zip(grid[row * 4 : row * 4 + 4], perm, strict=True))


def is_solvable(grid: tuple[int, ...]) -> bool:
    return len(completions(grid)) > 0


def minimum_moves(text: str) -> int | None:
    """Number of empty cells if solvable, else None (every move fills exactly one cell)."""
    grid = parse(text)
    if grid is None or not is_solvable(grid):
        return None
    return sum(1 for v in grid if v == 0)


def is_full_valid(grid: tuple[int, ...]) -> bool:
    return not (0 in grid or has_conflict(grid))
