"""Terminal session for the math grid game (see games/math_grid/GAME_SPEC.md)."""

from __future__ import annotations

from games.math_grid.levels import Level
from games.math_grid.rules import MathGridGame, MathGridState

KEYS_LINE = (
    "Keys: w/s a/d or arrows move, + - * set, x clear, u undo, r restart, q quit"
)

UP_KEYS = ("UP", "w")
DOWN_KEYS = ("DOWN", "s")
LEFT_KEYS = ("LEFT", "a")
RIGHT_KEYS = ("RIGHT", "d")
OP_KEYS = ("+", "-", "*")


class Session:
    def __init__(self, levels: list[Level]) -> None:
        if not levels:
            raise ValueError("at least one level is required")
        self._levels = list(levels)
        self._games: list[MathGridGame] = [
            MathGridGame(level.text) for level in self._levels
        ]
        self.level_index = 0
        self.done = False
        self._reset_level(0)

    def _reset_level(self, index: int) -> None:
        self.level_index = index
        self._game = self._games[index]
        self.state: MathGridState = self._game.initial_state()
        self.moves = 0
        self._history: list[MathGridState] = []
        self.cursor_row = 0
        self.cursor_slot = 0

    @property
    def _level(self) -> Level:
        return self._levels[self.level_index]

    def _is_solved(self) -> bool:
        return self._game.is_won(self.state)

    def handle_key(self, key: str) -> None:
        if self.done:
            return

        if key in UP_KEYS:
            if self.cursor_row > 0:
                self.cursor_row -= 1
            return
        if key in DOWN_KEYS:
            if self.cursor_row < 2:
                self.cursor_row += 1
            return
        if key in LEFT_KEYS:
            self.cursor_slot = 0
            return
        if key in RIGHT_KEYS:
            self.cursor_slot = 1
            return

        if key in OP_KEYS:
            self._set_operator(key)
            return
        if key == "x":
            self._clear_operator()
            return
        if key == "u":
            self._undo()
            return
        if key == "r":
            self._reset_level(self.level_index)
            return
        if key == "n":
            self._next()
            return
        if key == "q":
            self.done = True
            return

    def _set_operator(self, op: str) -> None:
        if self._is_solved():
            return
        row = self.cursor_row
        slot = self.cursor_slot
        if self.state.ops[row][slot] == op:
            return
        new_state = self._game.apply(self.state, (row, slot, op))
        self._history.append(self.state)
        self.state = new_state
        self.moves += 1

    def _clear_operator(self) -> None:
        if self._is_solved():
            return
        row = self.cursor_row
        slot = self.cursor_slot
        pair = self.state.ops[row]
        if pair[slot] == "":
            return
        new_pair: tuple[str, str] = ("", pair[1]) if slot == 0 else (pair[0], "")
        new_ops = list(self.state.ops)
        new_ops[row] = new_pair
        new_state = MathGridState(
            numbers=self.state.numbers,
            rows=self.state.rows,
            ops=(new_ops[0], new_ops[1], new_ops[2]),
        )
        self._history.append(self.state)
        self.state = new_state
        self.moves += 1

    def _undo(self) -> None:
        if not self._history:
            return
        self.state = self._history.pop()
        self.moves -= 1

    def _next(self) -> None:
        if not self._is_solved():
            return
        if self.level_index + 1 < len(self._levels):
            self._reset_level(self.level_index + 1)
        else:
            self.done = True

    def _status(self) -> str:
        if not self._is_solved():
            return ""
        if self.level_index + 1 < len(self._levels):
            return "Solved! Press n for the next level."
        return "Solved the last level! Press n to finish."

    def _op_cell(self, row: int, slot: int) -> str:
        op = self.state.ops[row][slot]
        content = op if op != "" else "_"
        if row == self.cursor_row and slot == self.cursor_slot:
            return f"> {content} <"
        return f"[ {content} ]"

    def _puzzle_row(self, index: int) -> str:
        a, b, c, r = self.state.rows[index]
        line = (
            f"{a:^5}"
            + self._op_cell(index, 0)
            + f"{b:^5}"
            + self._op_cell(index, 1)
            + f"{c:^5}"
            + "="
            + f"{r:^5}"
        )
        return line.rstrip()

    def frame(self) -> str:
        lines: list[str] = []
        lines.append(
            f"Math grid - level {self.level_index + 1}/{len(self._levels)}: "
            f"{self._level.name}"
        )
        lines.append("".join(f"{n:^5}" for n in self.state.numbers))
        for i in range(3):
            lines.append(self._puzzle_row(i))
        lines.append(f"Moves: {self.moves}  Best: {self._level.min_moves}")
        lines.append(self._status())
        lines.append(KEYS_LINE)
        return "\n".join(lines)
