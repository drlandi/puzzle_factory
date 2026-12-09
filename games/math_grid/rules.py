from dataclasses import dataclass
from typing import cast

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

    if op1 != "*" and op2 == "*":
        return calc(a, calc(b, c, "*"), op1)
    return calc(calc(a, b, op1), c, op2)


def is_solvable(state: MathGridState) -> bool:
    ops_list = ["+", "-", "*"]
    for row in state.rows:
        a, b, c, r = row
        if not any(evaluate_row(a, b, c, op1, op2) == r for op1 in ops_list for op2 in ops_list):
            return False
    return True


class MathGridGame(Game[MathGridState, tuple[int, int, str]]):
    def __init__(self, level_text: str) -> None:
        self._initial_state = self.deserialize(level_text)

    def initial_state(self) -> MathGridState:
        return self._initial_state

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
        row_idx, slot, op = move
        if not (isinstance(row_idx, int) and isinstance(slot, int) and isinstance(op, str)):
            raise IllegalMoveError
        if row_idx not in (0, 1, 2) or slot not in (0, 1) or op not in ("+", "-", "*"):
            raise IllegalMoveError
        if state.ops[row_idx][slot] == op:
            raise IllegalMoveError

        new_ops_list = [list(r) for r in state.ops]
        new_ops_list[row_idx][slot] = op
        new_ops = (
            (new_ops_list[0][0], new_ops_list[0][1]),
            (new_ops_list[1][0], new_ops_list[1][1]),
            (new_ops_list[2][0], new_ops_list[2][1]),
        )
        return MathGridState(state.numbers, state.rows, new_ops)

    def is_won(self, state: MathGridState) -> bool:
        for r in range(3):
            if "" in state.ops[r]:
                return False
            a, b, c, target = state.rows[r]
            if evaluate_row(a, b, c, state.ops[r][0], state.ops[r][1]) != target:
                return False
        return True

    def serialize(self, state: MathGridState) -> str:
        lines = [" ".join(map(str, state.numbers))]
        for r in state.rows:
            lines.append(f"{r[0]} {r[1]} {r[2]} {r[3]}")
        return "\n".join(lines)

    def deserialize(self, text: str) -> MathGridState:
        lines = text.splitlines()
        if len(lines) != 4:
            raise ValueError

        def parse_int(s: str) -> int:
            if not s.lstrip("-").isdigit():
                raise ValueError
            if len(s) > 1 and s.startswith("0"):
                raise ValueError
            if s.startswith("-0"):
                raise ValueError
            val = int(s)
            if abs(val) > 99:
                raise ValueError
            return val

        try:
            num_row = [int(x) for x in lines[0].split(" ")]
            if len(num_row) != 4 or sorted(num_row) != [1, 2, 3, 4]:
                raise ValueError
            rows = []
            for i in range(1, 4):
                parts = lines[i].split(" ")
                if len(parts) != 4:
                    raise ValueError
                a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
                if len({a, b, c}) != 3 or any(n not in {1, 2, 3, 4} for n in [a, b, c]):
                    raise ValueError
                rows.append((a, b, c, parse_int(parts[3])))
        except (ValueError, IndexError):
            raise ValueError

        return MathGridState(
            cast(tuple[int, int, int, int], tuple(num_row)),
            (rows[0], rows[1], rows[2]),
            (("", ""), ("", ""), ("", "")),
        )
