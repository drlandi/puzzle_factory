from typing import Final

from engine.base import IllegalMoveError
from games.sliding_puzzle.levels import Level
from games.sliding_puzzle.rules import SlidingGame, SlidingState


class Session:
    def __init__(self, levels: list[Level]) -> None:
        if not levels:
            raise ValueError("Empty levels list")
        self._levels: Final = levels
        self.level_index = 0
        self.moves = 0
        self.done = False
        self._history: list[SlidingState] = []
        self._load_current_level()

    def _load_current_level(self) -> None:
        self._game = SlidingGame(self._levels[self.level_index].text)
        self.state = self._game.initial_state()
        self.moves = 0
        self._history = []

    def handle_key(self, key: str) -> None:
        if self.done:
            return

        if key in ("w", "UP", "s", "DOWN", "a", "LEFT", "d", "RIGHT"):
            if self._game.is_won(self.state):
                return
            move_map: Final = {"w": "D", "UP": "D", "s": "U", "DOWN": "U", "a": "R", "LEFT": "R", "d": "L", "RIGHT": "L"}
            move = move_map[key]
            try:
                new_state = self._game.apply(self.state, move)
                self._history.append(self.state)
                self.state = new_state
                self.moves += 1
            except IllegalMoveError:
                pass
        elif key == "u":
            if self._history:
                self.state = self._history.pop()
                self.moves -= 1
        elif key == "r":
            self._load_current_level()
        elif key == "n":
            if self._game.is_won(self.state):
                if self.level_index < len(self._levels) - 1:
                    self.level_index += 1
                    self._load_current_level()
                else:
                    self.done = True
        elif key == "q":
            self.done = True

    def frame(self) -> str:
        level = self._levels[self.level_index]
        title = f"Sliding puzzle - level {self.level_index + 1}/{len(self._levels)}: {level.name}"
        
        rows: list[str] = []
        for r in range(self.state.height):
            start = r * self.state.width
            row_tiles = self.state.tiles[start : start + self.state.width]
            row_str = "".join(f"{str(t) if t != 0 else '.':>3}" for t in row_tiles)
            rows.append(row_str)
        
        move_line = f"Moves: {self.moves}  Best: {level.min_moves}"
        
        status = ""
        if self._game.is_won(self.state):
            if self.level_index < len(self._levels) - 1:
                status = "Solved! Press n for the next level."
            else:
                status = "Solved the last level! Press n to finish."
        
        keys = "Keys: wasd/arrows slide a tile, u undo, r restart, q quit"
        
        return "\n".join([title] + rows + [move_line, status, keys])
