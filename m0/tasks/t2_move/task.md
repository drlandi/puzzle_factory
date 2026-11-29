# T2: apply a move, detect a win

Write the file `moves.py` containing two public functions:

```python
def apply_move(state: State, move: str) -> State | None
def is_won(state: State) -> bool
```

`State` is defined in the provided `state.py`. A working `parse_level` is provided in `parse.py` (the tests use it to build states). You do not need it in `moves.py`.

## Rules for `apply_move`

- `move` is one of `"U"`, `"D"`, `"L"`, `"R"` (uppercase). `U` is row - 1, `D` is row + 1, `L` is col - 1, `R` is col + 1. Any other value (lowercase, empty string, longer text) raises `ValueError`.
- Let `target` be the player's cell plus the move direction.
- Cells outside the grid (`row < 0`, `row >= height`, `col < 0`, `col >= width`) count as walls.
- If `target` is a wall or outside the grid, the move is illegal: return `None`.
- If `target` holds a box, the player pushes it one cell further in the same direction. The push is legal only if that next cell is inside the grid, is not a wall and holds no box. If it is not legal, return `None`. Only one box can be pushed at a time.
- On a legal move return a **new** `State` with the player at `target` and the pushed box (if any) moved. `height`, `width`, `walls` and `goals` do not change. Never modify the input state.
- Goals do not block movement: the player and boxes may stand on goal cells.

## Rules for `is_won`

Return `True` if every box is on a goal cell, otherwise `False`. A state with no boxes is won.
