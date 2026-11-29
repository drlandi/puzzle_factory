# T5: dead squares and deadlocks

Write the file `deadlock.py` containing two public functions:

```python
def dead_squares(state: State) -> frozenset[Cell]
def is_deadlocked(state: State) -> bool
```

`State` and `Cell` are defined in the provided `state.py`. A working `parse_level` is in `parse.py` (the tests use it).

## Definitions

- A **floor cell** is a cell inside the grid (`0 <= row < height`, `0 <= col < width`) that is not a wall. Goal cells are floor cells. Cells outside the grid are not floor cells.
- A box standing on floor cell `c` can be **pushed in direction d** (`d` is one of `(-1, 0)`, `(1, 0)`, `(0, -1)`, `(0, 1)`) if both `c + d` (where the box goes) and `c - d` (where the player must stand) are floor cells.
  Ignore every other box, and ignore whether the player can actually walk to `c - d`.
- A floor cell is **alive** if it is a goal cell, or if a box standing there can be pushed, one push after another, until it stands on a goal cell. Every cell the box passes through must be a floor cell, and every push must be allowed by the rule above.
- A floor cell that is not alive is **dead**.

## Functions

- `dead_squares(state)` returns the set of all dead floor cells. Walls and cells outside the grid are never in the set. The positions of boxes and of the player do not matter, only walls, grid size and goals.
- `is_deadlocked(state)` returns `True` if at least one box stands on a dead cell, otherwise `False`. A box standing on a goal is never on a dead cell.
- Do not modify the input.
