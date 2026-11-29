"""Reference solution for T4 (solve): breadth-first search, so the answer is a shortest one."""

from collections import deque

from moves import apply_move, is_won
from state import State


def solve(state: State) -> str | None:
    if is_won(state):
        return ""
    seen = {state}
    queue = deque([(state, "")])
    while queue:
        current, path = queue.popleft()
        for move in "UDLR":
            following = apply_move(current, move)
            if following is None or following in seen:
                continue
            if is_won(following):
                return path + move
            seen.add(following)
            queue.append((following, path + move))
    return None
