# Latin square (fill the grid so every row and column holds 1 to 4 once): rules specification (v1)

This file is the single source of truth. Tests check it. If code and this file disagree, the code is wrong.
The game uses `engine/base.py`, `engine/search.py` and `engine/terminal.py` unchanged.

Summary: a 4x4 grid, some cells pre-filled (fixed "givens"), the rest empty. The player puts a number 1 to 4 in an empty cell. The level is won when the whole grid is filled and every row and every column contains each of 1, 2, 3, 4 exactly once. Every level has exactly one solution.

## Level format (text)

Exactly 4 rows, one per line; each row is exactly 4 characters, each being one of `1`, `2`, `3`, `4` (a given, fixed) or `.` (an empty cell). No spaces, no other characters.

Rules for a valid level (otherwise `ValueError`):
- Exactly 4 rows after removing edge blank lines; every row exactly 4 characters from `1234.`.
- A trailing newline and leading or trailing empty lines are ignored; an empty line between rows is invalid. No spaces, no other characters, no trailing spaces.
- The parser does NOT check that the givens are consistent, nor that the level is solvable, nor that it has a unique solution (the solver and `check_levels` do).

Example level:

```
1...
..3.
.4..
...2
```

## State

`LatinState` is an immutable (frozen) dataclass, hashable and comparable by value, with fields:
- `givens`: `tuple[int, ...]` of length 16, row-major, `0` for a cell that is not a given, otherwise 1 to 4. Never changes during play.
- `cells`: `tuple[int, ...]` of length 16, row-major, the current content: 0 for empty, 1 to 4 otherwise. A given cell always has `cells[i] == givens[i]`.

Cell index `i = row * 4 + col`, with row and col 0-based, row 0 at the top.

## Moves

A move is a tuple `(index, value)` with `index` an int 0 to 15 and `value` an int 1 to 4. It writes `value` into cell `index`. Mistakes are ALLOWED: a move may create a duplicate in a row or column; the game does not refuse it (the player sees conflicts in the frame and can fix them).

A move is legal when ALL hold: it is a tuple of exactly two ints (bool is not accepted); `0 <= index <= 15`; `1 <= value <= 4`; `givens[index] == 0` (the cell is not a given); `cells[index] != value` (it changes the state).
Overwriting a non-given cell that already holds another number is legal. There is no "erase" move.

`legal_moves(state)` returns all legal moves sorted by `index` ascending, then `value` ascending.
`apply(state, move)` returns a new state with only `cells[index]` changed; the old state is unchanged. Any move that is not legal raises `engine.base.IllegalMoveError`.

## Win condition

`is_won(state)` is true exactly when no cell is 0 and every row and every column contains each of 1, 2, 3, 4 exactly once.

## Other rules: conflicts and solution count

`conflicts(state) -> frozenset[int]` (a function in `rules.py`) returns the set of cell indices `i` such that `cells[i] != 0` and another cell in the same row or the same column holds the same non-zero number (both cells of a clashing pair are in the set). Empty cells are never in the set.

`count_solutions(level_text, limit=2) -> int` (a function in `rules.py`, plain backtracking, no `Game` needed) returns the number of complete valid grids consistent with the givens, stopping as soon as it reaches `limit`. It raises `ValueError` for an invalid level text. Inconsistent givens give 0.

## Serialization

`serialize(state)` writes 4 lines joined by `\n`, no trailing newline: for each cell, the digit of `cells[i]` if non-zero, else `.`. Because givens cannot be recovered from this text, `deserialize(text)` reads the level format and builds a state where every non-`.` character is both a given and a cell value, and `.` is an empty cell. So `deserialize(serialize(s)) == s` holds only when every filled cell of `s` is a given; `serialize(deserialize(text)) == text` holds for every valid level text with no trailing newline. `deserialize` raises `ValueError` for an invalid level.

## Class

`games/latin_square/rules.py` defines the frozen dataclass `LatinState`, the class `LatinGame(level_text: str)` (a subclass of `engine.base.Game`), and the helpers `conflicts` and `count_solutions`. `initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`games/latin_square/solver.py`:
- `Solution` is a frozen dataclass with one field `moves: tuple[tuple[int, int], ...]`: the moves to play, one per empty cell of the level, each `(index, value)`, in index ascending order (empty tuple for an already solved level).
- `solve(level_text, max_states=200_000) -> Solution | None`: finds the completed grid by backtracking over empty cells in index order (not `shortest_path`). Every winning play needs exactly one move per empty cell when no cell is overwritten, so this is the MINIMUM number of moves, and since a level has a unique solution the answer is unique (for a level with several solutions it returns the one that is smallest in lexicographic order of the 16 cell values). Returns `None` if the givens are inconsistent or no completion exists. Raises `ValueError` for an invalid level. `max_states` counts the number of cells tried (value placements) in the backtracking; if it is exceeded, raise `engine.search.SearchLimitError`. Replaying the moves from the initial state always ends in a won state.

## Levels (v1)

`games/latin_square/level_data/` holds `index.txt` and one `<name>.txt` per level. `index.txt` has one line per level, `<name> <min_moves>`, in play order; blank lines and lines starting with `#` are ignored. `min_moves` is the number of empty cells (`.`) in the level.
`games/latin_square/levels.py` has the frozen dataclass `Level(name: str, text: str, min_moves: int)` and:
- `load_levels(directory: Path | None = None) -> list[Level]`: reads the pack (default: `level_data` next to `levels.py`); the level file text has its trailing newlines removed. It raises `ValueError` for: a line that is not `<name> <min_moves>`, a `name` with any character other than lowercase letters `a-z`, digits and `_`, a `min_moves` that is not plain ASCII digits or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index. Levels come back in index order.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level and returns one problem string per bad level, in level order, each containing the level's name; an empty list means all fine. Problems: invalid text (contains `invalid`), unsolvable (`unsolvable`: `solve` returns None, or `count_solutions(text, 2) == 0`), more than one solution (`unsolvable` is NOT used; contains `not unique`: `count_solutions(text, 2) == 2`), search limit hit (`search limit`), `len(solution.moves)` differs from `min_moves` (`min_moves`), already solved (`already solved`; then only this problem for that level). Check order per level: invalid, already solved, unsolvable, not unique, search limit, min_moves; report the first one that applies.

The pack has 7 levels, from `tiny` (1 empty cell) to the hardest (about 11 to 12 givens... any level with a unique solution; the last level has at most 4 givens' worth of help beyond uniqueness, i.e. it is a minimal-ish puzzle). Suggested progression of empty cells: 1, 2, 4, 7, 9, 11, 12 (each level has exactly one solution).

## Playing in the terminal (v1)

`games/latin_square/session.py` has `Session(levels: list[Level])` (raises `ValueError` for an empty list). Attributes: `level_index: int` (0-based), `state: LatinState`, `moves: int` (counted moves), `done: bool`, `cursor: int` (cell index 0 to 15, the selected cell). Each level starts with `moves == 0`, an empty undo history and `cursor == 0`.

`handle_key(key: str) -> None`:

| key | effect |
|---|---|
| `UP` or `w` | cursor up one row; ignored on row 0 (no wrap) |
| `DOWN` or `s` | cursor down one row; ignored on row 3 |
| `LEFT` or `a` | cursor left one column; ignored on column 0 |
| `RIGHT` or `d` | cursor right one column; ignored on column 3 |
| `1` `2` `3` `4` | write that number at the cursor cell: this is the move `(cursor, value)`; if it is not legal (given cell, or same value already there) it is ignored and not counted; otherwise it is applied, `moves` increases by 1 and the previous state is pushed on the undo history |
| `u` | undo the last counted move: restore the state and subtract 1 from `moves`. Nothing happens if there is nothing to undo |
| `r` | restart the level: state, `moves`, history reset; cursor back to 0 |
| `n` | only when the level is solved: go to the next level (reset as above). If it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

Number keys and `u` are ignored when the level is solved (cursor keys still work). After `done` is set, every key is ignored.

`frame() -> str` returns exactly these lines joined by `\n`, no trailing newline:

```
Latin square - level {level_index + 1}/{number of levels}: {name}
{4 board lines}
Moves: {moves}  Best: {min_moves}
{status line, empty string when there is nothing to say}
Keys: wasd/arrows move, 1-4 write, u undo, r restart, q quit
```

Each of the 4 board lines is built from its 4 cells, each cell written as 3 characters, joined without separator, no trailing spaces beyond that. A cell is the symbol (`.` for empty, otherwise the digit), then a marker: the symbol is surrounded as follows. The cell under the cursor is written `[x]`; any other cell is written ` x ` (space, symbol, space). Givens and player-written numbers look the same; a cell that is in `conflicts(state)` is written with a `!` in place of the left space (`!x ` for a conflict cell that is not under the cursor); for the cursor cell, a conflict is shown as `[x]` too (the cursor mark wins, no `!`).
Examples of a line: ` 1  .  3 [2]`, `!1 !1  3  2 `.
The status line is `Solved! Press n for the next level.` when the level is solved and it is not the last one, `Solved the last level! Press n to finish.` when it is the last one; otherwise, if `conflicts(state)` is non-empty, `Conflicts: {k}` with `k` the number of cells in the set; otherwise an empty string.

`games/latin_square/__main__.py` is the thin real-keyboard entry point (like the other games: `make_key_reader`, `run`, quiet Ctrl-C). No game logic; not covered by tests.
