"""Independent oracle for the Latin square tests: plain brute force over tuples.

Knows nothing about the game classes. A grid is a tuple of 16 ints, row-major, 0 for empty.
"""

from itertools import product

SIZE = 4
DIGITS = (1, 2, 3, 4)


def parse(text: str) -> tuple[int, ...] | None:
    lines = text.split("\n")
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    if len(lines) != SIZE:
        return None
    flat: list[int] = []
    for line in lines:
        if len(line) != SIZE or any(ch not in "1234." for ch in line):
            return None
        flat.extend(0 if ch == "." else int(ch) for ch in line)
    return tuple(flat)


def render(cells: tuple[int, ...]) -> str:
    return "\n".join(
        "".join("." if c == 0 else str(c) for c in cells[r * SIZE : (r + 1) * SIZE])
        for r in range(SIZE)
    )


def lines_of() -> list[tuple[int, ...]]:
    rows = [tuple(r * SIZE + c for c in range(SIZE)) for r in range(SIZE)]
    cols = [tuple(r * SIZE + c for r in range(SIZE)) for c in range(SIZE)]
    return rows + cols


def is_full_valid(cells: tuple[int, ...]) -> bool:
    if 0 in cells:
        return False
    return all(sorted(cells[i] for i in line) == [1, 2, 3, 4] for line in lines_of())


def conflict_set(cells: tuple[int, ...]) -> frozenset[int]:
    result: set[int] = set()
    for line in lines_of():
        for a in line:
            for b in line:
                if a != b and cells[a] != 0 and cells[a] == cells[b]:
                    result.add(a)
    return frozenset(result)


def all_solutions(givens: tuple[int, ...]) -> list[tuple[int, ...]]:
    """Every complete valid grid consistent with the givens, in lexicographic order."""
    # enumerate the 24 valid rows, then combine row by row
    perms = [p for p in product(DIGITS, repeat=SIZE) if len(set(p)) == SIZE]
    found: list[tuple[int, ...]] = []

    def fits(row_index: int, row: tuple[int, ...]) -> bool:
        return all(
            givens[row_index * SIZE + c] in (0, row[c]) for c in range(SIZE)
        )

    def extend(rows: list[tuple[int, ...]]) -> None:
        if len(rows) == SIZE:
            found.append(tuple(v for row in rows for v in row))
            return
        for p in perms:
            if not fits(len(rows), p):
                continue
            if any(p[c] == prev[c] for prev in rows for c in range(SIZE)):
                continue
            extend([*rows, p])

    extend([])
    return found


def solution_count(text: str) -> int | None:
    givens = parse(text)
    if givens is None:
        return None
    return len(all_solutions(givens))


def minimum_moves(text: str) -> int | None:
    """Number of empty cells if the level has a solution, else None."""
    givens = parse(text)
    if givens is None or not all_solutions(givens):
        return None
    return sum(1 for v in givens if v == 0)


def first_solution(text: str) -> tuple[int, ...] | None:
    givens = parse(text)
    if givens is None:
        return None
    sols = all_solutions(givens)
    return sols[0] if sols else None
