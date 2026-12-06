from collections import deque
from typing import TypeVar

from engine.base import Game

State = TypeVar("State")
Move = TypeVar("Move")


class SearchLimitError(RuntimeError):
    """The search exceeded the maximum number of allowed states."""


def shortest_path(game: Game[State, Move], max_states: int = 200_000) -> list[Move] | None:
    """Performs a breadth-first search to find the shortest path to a winning state."""
    start_node = game.initial_state()

    # The start state counts as 1.
    states_visited = 1
    if states_visited > max_states:
        raise SearchLimitError(f"Exceeded search limit of {max_states} states")

    if game.is_won(start_node):
        return []

    # Map state to (parent_state, move_that_got_here)
    parent_map: dict[State, tuple[State, Move | None]] = {start_node: (start_node, None)}
    queue: deque[State] = deque([start_node])

    while queue:
        current_state = queue.popleft()

        for move in game.legal_moves(current_state):
            next_state = game.apply(current_state, move)

            if next_state not in parent_map:
                states_visited += 1
                if states_visited > max_states:
                    raise SearchLimitError(f"Exceeded search limit of {max_states} states")

                parent_map[next_state] = (current_state, move)

                if game.is_won(next_state):
                    # Reconstruct path
                    path: list[Move] = []
                    curr = next_state
                    while curr != start_node:
                        prev, m = parent_map[curr]
                        if m is not None:
                            path.append(m)
                        curr = prev
                    return path[::-1]

                queue.append(next_state)

    return None
