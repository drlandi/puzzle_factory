"""Independent oracle for the sliding puzzle tests: plain breadth-first search from the goal.

Knows nothing about the game classes: a state is a tuple of ints, 0 for the empty cell, row-major.
Moves are reversible, so the distance from the goal equals the minimum number of moves to reach it.
"""

from collections import deque
from functools import cache

ARROWS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def goal(height: int, width: int) -> tuple[int, ...]:
    return (*range(1, height * width), 0)


def parse(text: str) -> tuple[int, int, tuple[int, ...]]:
    rows = [line.split(" ") for line in text.strip("\n").split("\n")]
    flat = tuple(0 if token == "." else int(token) for row in rows for token in row)
    return len(rows), len(rows[0]), flat


def render(height: int, width: int, tiles: tuple[int, ...]) -> str:
    return "\n".join(
        " ".join("." if t == 0 else str(t) for t in tiles[r * width : (r + 1) * width])
        for r in range(height)
    )


@cache
def distances(height: int, width: int) -> dict[tuple[int, ...], int]:
    start = goal(height, width)
    table = {start: 0}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        blank = state.index(0)
        row, col = divmod(blank, width)
        for dr, dc in ARROWS:
            r, c = row + dr, col + dc
            if 0 <= r < height and 0 <= c < width:
                other = r * width + c
                nxt = list(state)
                nxt[blank], nxt[other] = nxt[other], nxt[blank]
                key = tuple(nxt)
                if key not in table:
                    table[key] = table[state] + 1
                    queue.append(key)
    return table


def minimum_moves(text: str) -> int | None:
    height, width, tiles = parse(text)
    return distances(height, width).get(tiles)
