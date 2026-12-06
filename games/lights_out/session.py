from typing import Final

from games.lights_out.levels import Level
from games.lights_out.rules import LightsOutGame, LightsOutState

KEYS_HELP: Final = "Keys: wasd/arrows move cursor, space press, u undo, r restart, q quit"


class Session:
    def __init__(self, levels: list[Level]) -> None:
        if not levels:
            raise ValueError("Level list cannot be empty.")
        self.levels = levels
        self.level_index = 0
        self.done = False
        self._history: list[LightsOutState] = []
        self._reset_level()

    def _reset_level(self) -> None:
        self.game = LightsOutGame(self.levels[self.level_index].text)
        self.state = self.game.initial_state()
        self.cursor = (0, 0)
        self.presses = 0
        self._history = []

    def handle_key(self, key: str) -> None:
        if self.done:
            return

        if key in ("w", "UP"):
            self.cursor = (max(0, self.cursor[0] - 1), self.cursor[1])
        elif key in ("s", "DOWN"):
            self.cursor = (min(self.game.initial_state().height - 1, self.cursor[0] + 1), self.cursor[1])
        elif key in ("a", "LEFT"):
            self.cursor = (self.cursor[0], max(0, self.cursor[1] - 1))
        elif key in ("d", "RIGHT"):
            self.cursor = (self.cursor[0], min(self.game.initial_state().width - 1, self.cursor[1] + 1))
        elif key == " ":
            if not self.game.is_won(self.state):
                self._history.append(self.state)
                self.state = self.game.apply(self.state, self.cursor)
                self.presses += 1
        elif key == "u":
            if self._history:
                self.state = self._history.pop()
                self.presses -= 1
        elif key == "r":
            self._reset_level()
        elif key == "n":
            if self.game.is_won(self.state):
                if self.level_index < len(self.levels) - 1:
                    self.level_index += 1
                    self._reset_level()
                else:
                    self.done = True
        elif key == "q":
            self.done = True

    def frame(self) -> str:
        level = self.levels[self.level_index]
        lines = [f"Lights Out - level {self.level_index + 1}/{len(self.levels)}: {level.name}"]

        for r in range(self.game.initial_state().height):
            row_chars = []
            for c in range(self.game.initial_state().width):
                lit = (r, c) in self.state.lit
                char = "O" if lit else "."
                if (r, c) == self.cursor:
                    row_chars.append(f"[{char}]")
                else:
                    row_chars.append(f" {char} ")
            lines.append("".join(row_chars))

        lines.append(f"Presses: {self.presses}  Best: {level.min_presses}")

        if self.game.is_won(self.state):
            if self.level_index < len(self.levels) - 1:
                lines.append("Solved! Press n for the next level.")
            else:
                lines.append("Solved the last level! Press n to finish.")
        else:
            lines.append("")

        lines.append(KEYS_HELP)
        return "\n".join(lines)
