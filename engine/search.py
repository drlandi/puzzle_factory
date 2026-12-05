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

    # Map state to (parent_state, move_that_got_here)
    parent_map: dict[State, tuple[State, Move]] = {}
    queue: deque[State] = deque([start_node])
    # The start state counts as 1.
    visited_states: set[State] = {start_node}

    if len(visited_states) > max_states:
        raise SearchLimitError(f"Exceeded search limit of {max_states} states")

    while queue:
        current_state = queue.popleft()

        if game.is_won(current_state):
            # Reconstruct path
            path: list[Move] = []
            curr = current_state
            while curr != start_node:
                prev, m = parent_map[curr]
                path.append(m)
                curr = prev
            return path[::-1]

        for move in game.legal_moves(current_state):
            next_state = game.apply(current_state, move)

            if next_state not in visited_states:
                if len(visited_states) + 1 > max_states:
                    raise SearchLimitError(f"Exceeded search limit of {max_states} states")

                visited_states.add(next_state)
                parent_map[next_state] = (current_state, move)
                queue.append(next_state)
            elif next_state == start_node:
                # Count the start state if we revisit it
                if len(visited_states) + 1 > max_states:
                    raise SearchLimitError(f"Exceeded search limit of {max_states} states")
                # We don't add to queue, just need it "visited" (it is already)

    return None
