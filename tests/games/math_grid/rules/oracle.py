"""Independent oracle for the math grid tests: brute force over operators, no game imports."""

from itertools import product

OPS = ("+", "-", "*")
PAIRS = tuple(product(OPS, OPS))


def evaluate(a: int, b: int, c: int, op1: str, op2: str) -> int:
    """Evaluate a op1 b op2 c with * before + and -, by explicit case analysis."""
    if op1 == "*" and op2 == "*":
        return a * b * c
    if op1 == "*":
        left = a * b
        return left + c if op2 == "+" else left - c
    if op2 == "*":
        right = b * c
        return a + right if op1 == "+" else a - right
    first = a + b if op1 == "+" else a - b
    return first + c if op2 == "+" else first - c


def pairs_for(a: int, b: int, c: int, r: int) -> list[tuple[str, str]]:
    return [(p, q) for (p, q) in PAIRS if evaluate(a, b, c, p, q) == r]


def parse(text: str) -> tuple[tuple[int, ...], list[tuple[int, int, int, int]]]:
    lines = text.strip("\n").split("\n")
    numbers = tuple(int(x) for x in lines[0].split(" "))
    rows = [tuple(int(x) for x in line.split(" ")) for line in lines[1:]]
    return numbers, rows


def solvable(text: str) -> bool:
    _, rows = parse(text)
    return all(pairs_for(*row) for row in rows)


def minimum_moves(text: str) -> int | None:
    """Six cells, one move each, if every row has a solution; otherwise None."""
    return 6 if solvable(text) else None


def expected_solution(text: str) -> list[tuple[int, int, str]]:
    _, rows = parse(text)
    moves: list[tuple[int, int, str]] = []
    for i, row in enumerate(rows):
        found = pairs_for(*row)
        p, q = found[0]
        moves.append((i, 0, p))
        moves.append((i, 1, q))
    return moves
