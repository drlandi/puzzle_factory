from typing import Final

from games.sokoban.levels import Level
from games.sokoban.rules import SokobanGame, SokobanState


class Session:
    def __init__(self, levels: list[Level]) -> None:
        if not levels:
            raise ValueError("No levels provided")
        self._levels: Final = levels
        self.level_index = 0
        self.done = False
        self._moves_count = 0
        self._pushes_count = 0
        self._history: list[tuple[SokobanState, bool]] = []
        self._load_level()

    def _load_level(self) -> None:
        level = self._levels[self.level_index]
        self._game = SokobanGame(level.text)
        self.state = self._game.initial_state()
        self._moves_count = 0
        self._pushes_count = 0
        self._history = []

    def handle_key(self, key: str) -> None:
        if self.done:
            return

        mapping = {
            "w": "U", "UP": "U",
            "s": "D", "DOWN": "D",
            "a": "L", "LEFT": "L",
            "d": "R", "RIGHT": "R",
        }

        if key in mapping:
            if self._game.is_won(self.state):
                return
            move = mapping[key]
            if move in self._game.legal_moves(self.state):
                new_state = self._game.apply(self.state, move)
                pushed = len(new_state.boxes & self.state.boxes) != len(new_state.boxes)
                self._history.append((self.state, pushed))
                self.state = new_state
                self._moves_count += 1
                if pushed:
                    self._pushes_count += 1
        elif key == "u":
            if self._history:
                prev_state, pushed = self._history.pop()
                self.state = prev_state
                self._moves_count -= 1
                if pushed:
                    self._pushes_count -= 1
        elif key == "r":
            self._load_level()
        elif key == "n":
            if self._game.is_won(self.state):
                if self.level_index < len(self._levels) - 1:
                    self.level_index += 1
                    self._load_level()
                else:
                    self.done = True
        elif key == "q":
            self.done = True

    def frame(self) -> str:
        level = self._levels[self.level_index]
        status = ""
        if self._game.is_won(self.state):
            if self.level_index < len(self._levels) - 1:
                status = "Solved! Press n for the next level."
            else:
                status = "Solved the last level! Press n to finish."

        lines = [
            f"Sokoban - level {self.level_index + 1}/{len(self._levels)}: {level.name}",
            self._game.serialize(self.state),
            f"Moves: {self._moves_count}  Pushes: {self._pushes_count}  Best: {level.min_moves}",
            status,
            "Keys: wasd/arrows move, u undo, r restart, q quit",
        ]
        return "\n".join(lines)

    @property
    def moves(self) -> int:
        return self._moves_count

    @property
    def pushes(self) -> int:
        return self._pushes_count
