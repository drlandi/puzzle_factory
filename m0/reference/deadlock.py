"""Reference solution for T5 (dead_squares, is_deadlocked)."""

from state import Cell, State

_DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def _floor_cells(state: State) -> set[Cell]:
    return {
        (r, c)
        for r in range(state.height)
        for c in range(state.width)
        if (r, c) not in state.walls
    }


def dead_squares(state: State) -> frozenset[Cell]:
    floor = _floor_cells(state)
    alive = set(state.goals)
    changed = True
    while changed:
        changed = False
        for r, c in floor - alive:
            for dr, dc in _DIRECTIONS:
                ahead = (r + dr, c + dc)
                behind = (r - dr, c - dc)
                if ahead in alive and behind in floor:
                    alive.add((r, c))
                    changed = True
                    break
    return frozenset(floor - alive)


def is_deadlocked(state: State) -> bool:
    dead = dead_squares(state)
    return any(box in dead for box in state.boxes)
