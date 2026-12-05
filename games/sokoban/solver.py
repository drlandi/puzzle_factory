from dataclasses import dataclass

from engine.search import shortest_path
from games.sokoban.rules import SokobanGame


@dataclass(frozen=True)
class Solution:
    moves: str
    pushes: int


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    """Finds the shortest solution to the Sokoban level."""
    game = SokobanGame(level_text)
    initial_state = game.initial_state()

    # The shortest_path search returns a list of moves (e.g., ["U", "R", ...])
    moves_list = shortest_path(game, max_states=max_states)

    if moves_list is None:
        return None

    # Calculate number of pushes by simulating the move sequence
    pushes = 0
    current_state = initial_state
    for move in moves_list:
        next_state = game.apply(current_state, move)
        if next_state.boxes != current_state.boxes:
            pushes += 1
        current_state = next_state

    return Solution(moves="".join(moves_list), pushes=pushes)
