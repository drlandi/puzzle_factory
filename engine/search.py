from collections import deque

from engine.base import Game, Move, State


class SearchLimitError(RuntimeError):
    """Reached too many states."""


def shortest_path(game: Game[State, Move], max_states: int = 200_000) -> list[Move] | None:
    start = game.initial_state()
    if max_states < 1:
        raise SearchLimitError

    queue: deque[State] = deque([start])
    parent_map: dict[State, tuple[State, Move]] = {}
    visited: set[State] = {start}
    states_count = 1

    if game.is_won(start):
        return []

    while queue:
        current = queue.popleft()

        for move in game.legal_moves(current):
            nxt = game.apply(current, move)
            if nxt not in visited:
                states_count += 1
                if states_count > max_states:
                    raise SearchLimitError
                visited.add(nxt)
                parent_map[nxt] = (current, move)
                if game.is_won(nxt):
                    path = []
                    curr = nxt
                    while curr != start:
                        curr, move = parent_map[curr]
                        path.append(move)
                    return path[::-1]
                queue.append(nxt)
    return None
