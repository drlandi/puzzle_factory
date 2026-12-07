from dataclasses import dataclass
from typing import Final

from engine.search import shortest_path
from games.sliding_puzzle.rules import SlidingGame, is_solvable


@dataclass(frozen=True)
class Solution:
    moves: str


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    game: Final = SlidingGame(level_text)
    state: Final = game.initial_state()

    if not is_solvable(state):
        return None

    path = shortest_path(game, max_states=max_states)
    if path is None:
        return None

    return Solution("".join(path))
