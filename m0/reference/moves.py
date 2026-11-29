"""Reference solution for T2 (apply_move, is_won). Also provided as a given file to T3."""

from state import Cell, State

_DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}


def _inside(state: State, cell: Cell) -> bool:
    return 0 <= cell[0] < state.height and 0 <= cell[1] < state.width


def apply_move(state: State, move: str) -> State | None:
    if move not in _DELTAS:
        raise ValueError(f"unknown move {move!r}")
    dr, dc = _DELTAS[move]
    target = (state.player[0] + dr, state.player[1] + dc)
    if not _inside(state, target) or target in state.walls:
        return None
    boxes = state.boxes
    if target in boxes:
        beyond = (target[0] + dr, target[1] + dc)
        if not _inside(state, beyond) or beyond in state.walls or beyond in boxes:
            return None
        boxes = (boxes - {target}) | {beyond}
    return State(state.height, state.width, state.walls, state.goals, frozenset(boxes), target)


def is_won(state: State) -> bool:
    return all(box in state.goals for box in state.boxes)
