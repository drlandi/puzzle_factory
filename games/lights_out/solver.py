from dataclasses import dataclass

from engine.search import shortest_path
from games.lights_out.rules import LightsOutGame


@dataclass(frozen=True)
class Solution:
    presses: tuple[tuple[int, int], ...]


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    """
    Finds the shortest sequence of presses to solve the level.
    Raises ValueError if level_text is invalid, lets SearchLimitError through.
    """
    game = LightsOutGame(level_text)
    path = shortest_path(game, max_states=max_states)

    if path is None:
        return None

    return Solution(presses=tuple(path))
