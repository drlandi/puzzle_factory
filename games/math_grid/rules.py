from dataclasses import dataclass
from typing import Final

from engine.base import Game, IllegalMoveError


@dataclass(frozen=True)
class MathGridState:
    numbers: tuple[int, int, int, int]
    rows: tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int]]
    ops: tuple[tuple[str, str], tuple[str, str], tuple[str, str]]


def evaluate_row(a: int, b: int, c: int, op1: str, op2: str) -> int:
    def calc(x: int, y: int, op: str) -> int:
        if op == "+":
            return x + y
        if op == "-":
            return x - y
        if op == "*":
            return x * y
        return 0

    if op1 == "*":
        return calc(a * b, c, op2)
    if op2 == "*":
        return calc(a, b * c, op1)
    return calc(calc(a, b, op1), c, op2)


def is_solvable(state: MathGridState) -> bool:
    ops_list: Final = ["+", "-", "*"]
    for row in state.rows:
        a, b, c, target = row
        if not any(evaluate_row(a, b, c, o1, o2) == target for o1 in ops_list for o2 in ops_list):
            return False
    return True


class MathGridGame(Game[MathGridState, tuple[int, int, str]]):
    def __init__(self, level_text: str) -> None:
        self._initial = self.deserialize(level_text)

    def initial_state(self) -> MathGridState:
        return self._initial

    def legal_moves(self, state: MathGridState) -> list[tuple[int, int, str]]:
        moves: list[tuple[int, int, str]] = []
        for r in range(3):
            for s in range(2):
                for op in ["+", "-", "*"]:
                    if state.ops[r][s] != op:
                        moves.append((r, s, op))
        return moves

    def apply(self, state: MathGridState, move: tuple[int, int, str]) -> MathGridState:
        if not isinstance(move, tuple) or len(move) != 3:
            raise IllegalMoveError
        r, s, op = move
        if not (isinstance(r, int) and isinstance(s, int) and isinstance(op, str)):
            raise IllegalMoveError
        if not (0 <= r < 3 and 0 <= s < 2 and op in "+-*"):
            raise IllegalMoveError
        if state.ops[r][s] == op:
            raise IllegalMoveError

        new_ops_list = [list(row) for row in state.ops]
        new_ops_list[r][s] = op
        new_ops = (tuple(new_ops_list[0]), tuple(new_ops_list[1]), tuple(new_ops_list[2]))
        return MathGridState(state.numbers, state.rows, new_ops)  # type: ignore[arg-type]

    def is_won(self, state: MathGridState) -> bool:
        for r in range(3):
            op1, op2 = state.ops[r]
            if op1 == "" or op2 == "":
                return False
            a, b, c, target = state.rows[r]
            if evaluate_row(a, b, c, op1, op2) != target:
                return False
        return True

    def serialize(self, state: MathGridState) -> str:
        lines = [" ".join(map(str, state.numbers))]
        for row in state.rows:
            lines.append(" ".join(map(str, row)))
        return "\n".join(lines)

    def deserialize(self, text: str) -> MathGridState:
        lines = [line for line in text.split("\n") if line.strip()]
        if len(lines) != 4:
            raise ValueError

        def parse_row(line: str) -> list[str]:
            if line.strip() != line or "  " in line:
                raise ValueError
            return line.split(" ")

        line1 = parse_row(lines[0])
        if len(line1) != 4 or sorted(line1) != ["1", "2", "3", "4"]:
            raise ValueError
        nums = (int(line1[0]), int(line1[1]), int(line1[2]), int(line1[3]))

        rows_list = []
        for i in range(1, 4):
            parts = parse_row(lines[i])
            if len(parts) != 4:
                raise ValueError
            a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
            if len({a, b, c}) != 3 or not all(1 <= x <= 4 for x in (a, b, c)):
                raise ValueError
            r_str = parts[3]
            if (r_str.startswith("0") and len(r_str) > 1) or r_str in ("+0", "-0", "") or not r_str.lstrip("-").isdigit():
                raise ValueError
            r_val = int(r_str)
            if abs(r_val) > 99:
                raise ValueError
            rows_list.append((a, b, c, r_val))

        return MathGridState(
            nums,
            (tuple(rows_list[0]), tuple(rows_list[1]), tuple(rows_list[2])),  # type: ignore[arg-type]
            (("", ""), ("", ""), ("", "")),
        )
