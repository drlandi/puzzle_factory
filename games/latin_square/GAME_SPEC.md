# Latin square (fill a grid so every row and column holds each number once): rules specification (v1)

This file is the single source of truth. If code and this file disagree, the code is wrong.
The game uses `engine/base.py` and `engine/search.py` unchanged.

Summary: the board is a 4x4 grid. Some cells are given (fixed clues), the others are empty. The player places a number 1 to 4 in an empty cell. The level is won when the grid is full and every row and every column contains each of 1, 2, 3, 4 exactly once. Mistakes (a number that repeats in its row or column) are **refused**, so a state never contains a conflict.

## Level format (text)

Always a 4x4 grid. One row per line; exactly 4 lines; each line is exactly 4 characters with **no separators**: a digit `1`, `2`, `3` or `4` is a given clue, `.` is an empty cell.

Rules for a valid level (otherwise `ValueError`):
- Exactly 4 rows of exactly 4 characters each. Any other character (spaces, other digits, `0`, letters, tabs) is invalid.
- A trailing newline and leading or trailing empty lines are ignored; an empty line between rows is invalid.
- No number may appear twice in the same row or twice in the same column (the parser rejects a level whose clues already conflict).
- Solvable or not is **not** checked by the parser (a level with no completion is valid text).
- A level that is already fully filled and valid is valid text (it is simply already solved).

Example:

```
1...
..3.
.4..
...2
```

## State

`LatinState` is an immutable (frozen) dataclass, hashable and comparable by value, with two fields:
- `cells`: `tuple[int, ...]` of length 16, row-major (index `row * 4 + col`, rows and columns counted from 0). Values: `0` is an empty cell, `1` to `4` a number.
- `fixed`: `tuple[bool, ...]` of length 16, `True` for a cell that was a clue in the level text. `fixed` never changes after parsing.

## Moves

A move is a tuple `(index, value)` of two ints: `index` in `0..15` (row-major cell index) and `value` in `1..4`. It means "write `value` into cell `index`".

A move is legal exactly when ALL of these hold:
- `index` is an int in `0..15` and `value` is an int in `1..4` (a `bool` is not accepted; a tuple of another length or a non-tuple is not legal);
- the cell `index` is not fixed;
- the cell `index` is empty (`0`);
- `value` does not already appear in the same row nor in the same column of that cell.

So a cell, once filled, cannot be overwritten (there is no "change a number" move; the player uses undo in the session). `legal_moves(state)` returns all legal moves sorted by `index` ascending, then `value` ascending. A cell with no allowed value simply contributes no move.

`apply(state, move)` returns a new state with that cell set; the old state is unchanged. Any move that is not legal raises `engine.base.IllegalMoveError`.

Every move fills exactly one empty cell, so a level with `e` empty cells is won after exactly `e` moves. This is why the minimum number of moves of a solvable level is always its number of empty cells.

## Win condition

`is_won(state)` is true exactly when no cell is `0`. (Because conflicting moves are refused and clues never conflict, a full grid always has every row and column holding 1, 2, 3, 4 once each.)

## Solvability (dead ends)

A state can be a dead end: it has an empty cell and no legal move can ever complete the grid. The rules do not detect this; `legal_moves` may be empty while `is_won` is false. A level is **solvable** when some sequence of legal moves reaches a won state. The session shows a status message when there is no legal move and the level is not won (see Playing).

## Serialization

`serialize(state)` writes the level format: 4 lines of 4 characters, digits for numbers (filled by the player or fixed alike) and `.` for empty cells, rows joined by `\n`, no trailing newline. Note the text does not keep which cells were clues: `deserialize(serialize(s))` makes every non-empty cell fixed, so equality `deserialize(serialize(s)) == s` holds only when `s` has all its filled cells fixed (as an initial state does). `serialize(deserialize(text)) == text` for a valid level text with no trailing newline. `deserialize` raises `ValueError` for an invalid level.

## Class

`games/latin_square/rules.py` defines the frozen dataclass `LatinState`, the class `LatinGame(level_text: str)` (a subclass of `engine.base.Game`) and the helper `candidates(state, index) -> list[int]`: the values `1..4` that may be written into cell `index` right now, ascending (an empty list if the cell is fixed or filled; raises `ValueError` if `index` is not an int in `0..15`). `initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`games/latin_square/solver.py`:
- `Solution` is a frozen dataclass with one field `moves: tuple[tuple[int, int], ...]`, the moves `(index, value)` to play in order (empty tuple for an already solved level).
- `solve(level_text, max_states=200_000) -> Solution | None`: uses `engine.search.shortest_path` on `LatinGame` (breadth first search; every solution has the same length, so any solution is minimum). Ties follow `shortest_path`. Returns `None` for an unsolvable level. It raises `ValueError` for an invalid level and lets `engine.search.SearchLimitError` through. Replaying the moves always ends in a won state, and `len(moves)` equals the number of empty cells.
- Level packs must be built so that the solver never hits the limit (a level with up to about 9 empty cells is safe; the pack stays within that).

## Levels (v1)

`games/latin_square/level_data/` holds `index.txt` and one `<name>.txt` per level. `index.txt` has one line per level, `<name> <min_moves>`, in play order; blank lines and lines starting with `#` are ignored. Here `min_moves` is the number of empty cells of the level.

`games/latin_square/levels.py` has the frozen dataclass `Level(name: str, text: str, min_moves: int)` and:
- `load_levels(directory: Path | None = None) -> list[Level]`: reads the pack (default: `level_data` next to `levels.py`); the level file text has its trailing newlines removed. It raises `ValueError` for: a line that is not `<name> <min_moves>`, a `name` with any character other than lowercase letters `a-z`, digits and `_`, a `min_moves` that is not plain ASCII digits or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index. Levels come back in index order.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `solve` and returns one problem string per bad level, in level order, each containing the level's name; an empty list means all fine. Problems: invalid text (contains `invalid`), unsolvable (`unsolvable`), search limit hit (`search limit`), solver minimum differs from `min_moves` (`min_moves`), already solved (`already solved`; then only this problem for that level).

The pack has 7 levels, from 1 empty cell up to 9 empty cells, for example `first` (1 empty), `pair` (2), `row` (4), `corner` (5), `cross` (6), `spread` (8), `tough` (9). Every level must be solvable; the solution need not be unique (uniqueness is not required).

## Playing in the terminal (v1)

`games/latin_square/session.py` has `Session(levels: list[Level])` (raises `ValueError` for an empty list). Attributes: `level_index: int` (0-based), `state: LatinState`, `moves: int` (counted moves), `done: bool`, and a cursor `cursor: int` (cell index 0..15, starts at 0 on every level). Each level starts with `moves == 0`, `cursor == 0` and an empty undo history.

`handle_key(key: str) -> None`:

| key | effect |
|---|---|
| `w` or `UP` | move the cursor up one row; ignored on the top row |
| `s` or `DOWN` | move the cursor down one row; ignored on the bottom row |
| `a` or `LEFT` | move the cursor left one column; ignored on the leftmost column |
| `d` or `RIGHT` | move the cursor right one column; ignored on the rightmost column |
| `1`, `2`, `3`, `4` | write that number into the cursor cell using the move `(cursor, value)`. If the move is not legal it is ignored and not counted. If legal: apply it, `moves += 1`, push the previous state on the undo history |
| `u` | undo the last counted move: restore the state and subtract 1 from `moves`. Nothing happens if there is nothing to undo. The cursor does not move |
| `r` | restart the level: state, `moves`, `cursor` and history reset |
| `n` | only when the level is solved: go to the next level (reset as above). If it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

Number keys are ignored when the level is solved. Cursor keys and `u`, `r` still work when solved (cursor keys are harmless). After `done` is set, every key is ignored.

`frame() -> str` returns exactly these lines joined by `\n`, no trailing newline:

```
Latin square - level {level_index + 1}/{number of levels}: {name}
{4 board rows}
Moves: {moves}  Best: {min_moves}
{status line, empty string when there is nothing to say}
Keys: wasd/arrows move, 1-4 fill, u undo, r restart, q quit
```

(the board is 4 lines, so a frame has 9 lines in total: title, 4 board rows, moves line, status line, keys line... counted as: 1 title + 4 board + 1 moves + 1 status + 1 keys = 8 lines.)

Each board row is built from its 4 cells; each cell is 3 characters wide: for the cursor cell `[x]`, for a fixed (clue) cell ` x ` ... precisely: a cell is rendered as `x` = its digit, or `.` if empty; the cell text is `[x]` if it is the cursor cell, otherwise ` x ` (space, x, space). The 4 cell texts of a row are joined without a separator, so every row is exactly 12 characters, with no trailing-space trimming. Clue cells are not marked differently from player cells.

The status line is, in this order of priority:
1. `Solved! Press n for the next level.` when the level is solved and it is not the last one;
2. `Solved the last level! Press n to finish.` when it is solved and is the last one;
3. `Stuck: no legal move. Press u to undo.` when the level is not solved and `legal_moves` is empty;
4. otherwise the empty string.

`games/latin_square/__main__.py` is the thin real-keyboard entry point (`make_key_reader`, `run`, quiet Ctrl-C). No game logic; not covered by tests.
