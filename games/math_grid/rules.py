from dataclasses import dataclass
from typing import Final

from engine.base import Game, IllegalMoveError


@dataclass(frozen=True)
class MathGridState:
    numbers: tuple[int, ...]
    rows: tuple[tuple[int, int, int, int], ...]
    ops: tuple[tuple[str, str], ...]


def evaluate_row(a: int, b: int, c: int, op1: str, op2: str) -> int:
    def calc(x: int, y: int, op: str) -> int:
        if op == "+":
            return x + y
        if op == "-":
            return x - y
        if op == "*":
            return x * y
        raise ValueError(f"Unknown op {op}")

    # Standard precedence: * before +/-, left-to-right for + and -
    if op1 == "*":
        return calc(calc(a, b, "*"), c, op2)
    if op2 == "*":
        return calc(a, calc(b, c, "*"), op1)
    return calc(calc(a, b, op1), c, op2)


def is_solvable(state: MathGridState) -> bool:
    ops_list: Final = ["+", "-", "*"]
    for row in state.rows:
        a, b, c, r = row
        if not any(evaluate_row(a, b, c, o1, o2) == r for o1 in ops_list for o2 in ops_list):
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
            raise IllegalMoveError("Invalid move shape")
        r, s, op = move
        if not isinstance(r, int) or not isinstance(s, int) or not isinstance(op, str):
            raise IllegalMoveError("Invalid types")
        if not (0 <= r <= 2 and 0 <= s <= 1 and op in {"+", "-", "*"}):
            raise IllegalMoveError("Out of range or unknown op")
        if state.ops[r][s] == op:
            raise IllegalMoveError("Op already set")

        new_ops = [list(row) for row in state.ops]
        new_ops[r][s] = op
        return MathGridState(
            state.numbers,
            state.rows,
            tuple(tuple(row) for row in new_ops),  # type: ignore[misc]
        )

    def is_won(self, state: MathGridState) -> bool:
        for i, row in enumerate(state.rows):
            op1, op2 = state.ops[i]
            if op1 == "" or op2 == "":
                return False
            if evaluate_row(row[0], row[1], row[2], op1, op2) != row[3]:
                return False
        return True

    def serialize(self, state: MathGridState) -> str:
        lines = [" ".join(map(str, state.numbers))]
        for r in state.rows:
            lines.append(f"{r[0]} {r[1]} {r[2]} {r[3]}")
        return "\n".join(lines)

    def deserialize(self, text: str) -> MathGridState:
        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) != 4:
            raise ValueError("Invalid line count")

        for line in lines:
            if line != line.strip(" ") or "  " in line or line.strip() != line:
                raise ValueError("Invalid spacing")

        nums = list(map(int, lines[0].split()))
        if len(nums) != 4 or sorted(nums) != [1, 2, 3, 4]:
            raise ValueError("Invalid number row")

        rows = []
        for i in range(1, 4):
            parts = lines[i].split()
            if len(parts) != 4:
                raise ValueError("Invalid row structure")
            a, b, c, r_str = map(str, parts)
            a_val, b_val, c_val = int(a), int(b), int(c)
            if {a_val, b_val, c_val} != {1, 2, 3, 4} - {a_val} and len({a_val, b_val, c_val}) != 3:
                raise ValueError("Invalid numbers")
            if not all(1 <= x <= 4 for x in (a_val, b_val, c_val)):
                raise ValueError("Numbers out of range")
            
            if (r_str.startswith("-") and r_str[1:] == "0") or (not r_str.startswith("-") and r_str == "-0"):
                raise ValueError("Invalid -0")
            if (r_str.startswith("0") and len(r_str) > 1) or (r_str.startswith("-0") and len(r_str) > 2):
                raise ValueError("Leading zero")
            if not r_str.lstrip("-").isdigit():
                raise ValueError("Invalid integer")
            r_val = int(r_str)
            if abs(r_val) > 99:
                raise ValueError("Result out of range")
            rows.append((a_val, b_val, c_val, r_val))

        return MathGridState(tuple(nums), tuple(rows), (("", ""), ("", ""), ("", "")))
