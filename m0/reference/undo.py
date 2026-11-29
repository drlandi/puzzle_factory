"""Reference solution for T3 (Game with undo)."""

from moves import apply_move
from state import State


class Game:
    def __init__(self, state: State) -> None:
        self._state = state
        self._history: list[State] = []

    @property
    def state(self) -> State:
        return self._state

    @property
    def history_length(self) -> int:
        return len(self._history)

    def move(self, move: str) -> bool:
        new = apply_move(self._state, move)
        if new is None:
            return False
        self._history.append(self._state)
        self._state = new
        return True

    def undo(self) -> bool:
        if not self._history:
            return False
        self._state = self._history.pop()
        return True
