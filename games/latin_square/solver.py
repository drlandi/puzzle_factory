"""Latin square solver: breadth-first search for a shortest filling sequence."""

from dataclasses import dataclass

from engine.search import shortest_path
from games.latin_square.rules import LatinGame


@dataclass(frozen=True)
class Solution:
    """The moves to play, in order, each a (cell index, value) tuple."""

    moves: tuple[tuple[int, int], ...]


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    """Return a shortest solution for the level, or None if it is unsolvable."""
    game = LatinGame(level_text)
    path = shortest_path(game, max_states)
    if path is None:
        return None
    return Solution(moves=tuple(path))
