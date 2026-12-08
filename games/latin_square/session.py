"""Latin square terminal session: pure, no I/O. The frame text is exact."""

from games.latin_square.levels import Level
from games.latin_square.rules import CELLS, SIZE, LatinGame, LatinState

_KEYS_LINE = "Keys: wasd/arrows move, 1-4 fill, u undo, r restart, q quit"

_UP = ("w", "UP")
_DOWN = ("s", "DOWN")
_LEFT = ("a", "LEFT")
_RIGHT = ("d", "RIGHT")


class Session:
    """A playable Latin square session over a list of levels."""

    def __init__(self, levels: list[Level]) -> None:
        if not levels:
            raise ValueError("at least one level is required")
        self._levels = levels
        self.level_index = 0
        self._game = LatinGame(levels[0].text)
        self.state: LatinState = self._game.initial_state()
        self.moves = 0
        self.done = False
        self.cursor = 0
        self._history: list[LatinState] = []

    def _reset(self) -> None:
        level = self._levels[self.level_index]
        self._game = LatinGame(level.text)
        self.state = self._game.initial_state()
        self.moves = 0
        self.cursor = 0
        self._history = []

    def handle_key(self, key: str) -> None:
        if self.done:
            return
        if key in _UP:
            if self.cursor >= SIZE:
                self.cursor -= SIZE
        elif key in _DOWN:
            if self.cursor < CELLS - SIZE:
                self.cursor += SIZE
        elif key in _LEFT:
            if self.cursor % SIZE != 0:
                self.cursor -= 1
        elif key in _RIGHT:
            if self.cursor % SIZE != SIZE - 1:
                self.cursor += 1
        elif key in ("1", "2", "3", "4"):
            self._write(int(key))
        elif key == "u":
            self._undo()
        elif key == "r":
            self._reset()
        elif key == "n":
            self._next()
        elif key == "q":
            self.done = True

    def _write(self, value: int) -> None:
        if self._game.is_won(self.state):
            return
        move = (self.cursor, value)
        if move not in self._game.legal_moves(self.state):
            return
        self._history.append(self.state)
        self.state = self._game.apply(self.state, move)
        self.moves += 1

    def _undo(self) -> None:
        if not self._history:
            return
        self.state = self._history.pop()
        self.moves -= 1

    def _next(self) -> None:
        if not self._game.is_won(self.state):
            return
        if self.level_index == len(self._levels) - 1:
            self.done = True
            return
        self.level_index += 1
        self._reset()

    def _status(self) -> str:
        if self._game.is_won(self.state):
            if self.level_index == len(self._levels) - 1:
                return "Solved the last level! Press n to finish."
            return "Solved! Press n for the next level."
        if not self._game.legal_moves(self.state):
            return "Stuck: no legal move. Press u to undo."
        return ""

    def _cell_text(self, index: int) -> str:
        value = self.state.cells[index]
        ch = str(value) if value != 0 else "."
        if index == self.cursor:
            return f"[{ch}]"
        return f" {ch} "

    def frame(self) -> str:
        level = self._levels[self.level_index]
        rows: list[str] = []
        for row in range(SIZE):
            rows.append(
                "".join(self._cell_text(row * SIZE + col) for col in range(SIZE))
            )
        lines = [
            f"Latin square - level {self.level_index + 1}/{len(self._levels)}: {level.name}",
            *rows,
            f"Moves: {self.moves}  Best: {level.min_moves}",
            self._status(),
            _KEYS_LINE,
        ]
        return "\n".join(lines)
