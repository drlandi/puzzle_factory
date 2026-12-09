"""Rules for the math grid game (see games/math_grid/GAME_SPEC.md)."""

from __future__ import annotations

from dataclasses import dataclass

from engine.base import Game, IllegalMoveError

OPS: tuple[str, str, str] = ("+", "-", "*")
EMPTY_OPS: tuple[tuple[str, str], tuple[str, str], tuple[str, str]] = (
    ("", ""),
    ("", ""),
    ("", ""),
)

Row = tuple[int, int, int, int]
Move = tuple[int, int, str]


@dataclass(frozen=True)
class MathGridState:
    numbers: tuple[int, int, int, int]
    rows: tuple[Row, Row, Row]
    ops: tuple[tuple[str, str], tuple[str, str], tuple[str, str]]


def evaluate_row(a: int, b: int, c: int, op1: str, op2: str) -> int:
    """Value of ``a op1 b op2 c`` with normal precedence (``*`` first)."""
    if op1 == "*":
        first = a * b
        return first + c if op2 == "+" else first - c if op2 == "-" else first * c
    if op2 == "*":
        rest = b * c
        return a + rest if op1 == "+" else a - rest
    if op1 == "+":
        base = a + b
        return base + c if op2 == "+" else base - c
    base = a - b
    return base + c if op2 == "+" else base - c


def _row_solvable(a: int, b: int, c: int, r: int) -> bool:
    return any(evaluate_row(a, b, c, op1, op2) == r for op1 in OPS for op2 in OPS)


def is_solvable(state: MathGridState) -> bool:
    for a, b, c, r in state.rows:
        if not _row_solvable(a, b, c, r):
            return False
    return True


def _is_ascii_digits(text: str) -> bool:
    return len(text) > 0 and all("0" <= ch <= "9" for ch in text)


def _parse_cell_number(text: str, allowed: tuple[int, ...]) -> int:
    if not _is_ascii_digits(text):
        raise ValueError(f"invalid number cell: {text!r}")
    value = int(text)
    if value not in allowed:
        raise ValueError(f"number out of range: {text!r}")
    return value


def _parse_target(text: str) -> int:
    body = text
    negative = False
    if body.startswith("-"):
        negative = True
        body = body[1:]
    if not _is_ascii_digits(body):
        raise ValueError(f"invalid target: {text!r}")
    if len(body) > 1 and body[0] == "0":
        raise ValueError(f"leading zero in target: {text!r}")
    if negative and body == "0":
        raise ValueError(f"negative zero in target: {text!r}")
    value = int(body)
    if value > 99:
        raise ValueError(f"target out of range: {text!r}")
    return -value if negative else value


def _parse_row_cells(line: str) -> list[str]:
    cells = line.split(" ")
    if len(cells) != 4:
        raise ValueError(f"row must have exactly 4 cells: {line!r}")
    for cell in cells:
        if cell == "" or cell != cell.strip():
            raise ValueError(f"invalid cell in row: {line!r}")
        for ch in cell:
            if not ("0" <= ch <= "9") and ch != "-":
                raise ValueError(f"invalid character in row: {line!r}")
    return cells


def _parse_level(text: str) -> MathGridState:
    if not isinstance(text, str):
        raise TypeError("level text must be a string")
    lines = text.split("\n")
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    if len(lines) != 4:
        raise ValueError("level must have exactly 4 non-empty lines")

    number_cells = _parse_row_cells(lines[0])
    n0 = _parse_cell_number(number_cells[0], (1, 2, 3, 4))
    n1 = _parse_cell_number(number_cells[1], (1, 2, 3, 4))
    n2 = _parse_cell_number(number_cells[2], (1, 2, 3, 4))
    n3 = _parse_cell_number(number_cells[3], (1, 2, 3, 4))
    numbers: tuple[int, int, int, int] = (n0, n1, n2, n3)
    if sorted(numbers) != [1, 2, 3, 4]:
        raise ValueError("number row must be a permutation of 1 2 3 4")

    rows: list[Row] = []
    for line in lines[1:]:
        cells = _parse_row_cells(line)
        a = _parse_cell_number(cells[0], (1, 2, 3, 4))
        b = _parse_cell_number(cells[1], (1, 2, 3, 4))
        c = _parse_cell_number(cells[2], (1, 2, 3, 4))
        if len({a, b, c}) != 3:
            raise ValueError("a, b, c must be pairwise different")
        r = _parse_target(cells[3])
        rows.append((a, b, c, r))

    return MathGridState(
        numbers=numbers,
        rows=(rows[0], rows[1], rows[2]),
        ops=EMPTY_OPS,
    )


def _is_index(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class MathGridGame(Game[MathGridState, Move]):
    def __init__(self, level_text: str) -> None:
        self.level_text = level_text
        self._initial = _parse_level(level_text)

    def initial_state(self) -> MathGridState:
        return self._initial

    def legal_moves(self, state: MathGridState) -> list[Move]:
        moves: list[Move] = []
        for row in range(3):
            for slot in range(2):
                current = state.ops[row][slot]
                for op in OPS:
                    if op != current:
                        moves.append((row, slot, op))
        return moves

    def apply(self, state: MathGridState, move: object) -> MathGridState:
        if not isinstance(move, tuple) or len(move) != 3:
            raise IllegalMoveError(f"illegal move: {move!r}")
        row, slot, op = move
        if not _is_index(row) or not _is_index(slot):
            raise IllegalMoveError(f"illegal move: {move!r}")
        if not isinstance(op, str):
            raise IllegalMoveError(f"illegal move: {move!r}")
        if not (0 <= row <= 2) or not (0 <= slot <= 1) or op not in OPS:
            raise IllegalMoveError(f"illegal move: {move!r}")
        if state.ops[row][slot] == op:
            raise IllegalMoveError(f"illegal move: {move!r}")
        new_rows = list(state.ops)
        pair = new_rows[row]
        new_pair: tuple[str, str] = (op, pair[1]) if slot == 0 else (pair[0], op)
        new_rows[row] = new_pair
        return MathGridState(
            numbers=state.numbers,
            rows=state.rows,
            ops=(new_rows[0], new_rows[1], new_rows[2]),
        )

    def is_won(self, state: MathGridState) -> bool:
        for (op1, op2), (a, b, c, r) in zip(state.ops, state.rows):
            if op1 == "" or op2 == "":
                return False
            if evaluate_row(a, b, c, op1, op2) != r:
                return False
        return True

    def serialize(self, state: MathGridState) -> str:
        lines: list[str] = [" ".join(str(n) for n in state.numbers)]
        for a, b, c, r in state.rows:
            lines.append(f"{a} {b} {c} {r}")
        return "\n".join(lines)

    def deserialize(self, text: str) -> MathGridState:
        return _parse_level(text)
