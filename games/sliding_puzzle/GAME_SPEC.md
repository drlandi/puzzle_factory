# Sliding puzzle (the "8-puzzle" family): rules specification (v1, human-approved by merging)

This file is the single source of truth. `tests/games/sliding_puzzle/` checks it. If code and this file disagree, the code is wrong.
Third game of the factory: it uses `engine/base.py`, `engine/search.py` and `engine/terminal.py` unchanged.

## Level format (text)

Numbered tiles on a rectangle with one empty cell. One row per line; the cells of a row are separated by **exactly one space**; a tile is written as its number in plain decimal digits (no sign, no leading zero), the empty cell as `.`.

Rules for a valid level (otherwise `ValueError`):
- 2 to 4 rows and 2 to 4 columns; every row has the same number of cells.
- With `n = rows * columns`, the cells hold each of `1 .. n-1` exactly once and exactly one `.`.
- A trailing newline and leading or trailing empty lines are ignored; an empty line between rows is invalid. No other characters, no extra spaces.
- Solvable or not is **not** checked by the parser.

The goal arrangement is `1 2 3 ... n-1` in row-major order with `.` last (bottom-right).

## State

`SlidingState` is an immutable (frozen) dataclass, hashable and comparable by value, with fields `height` (int), `width` (int) and `tiles` (`tuple[int, ...]`, row-major, **0 means the empty cell**).

## Moves

A move is one of the strings `"U"`, `"D"`, `"L"`, `"R"`: the direction in which the **empty cell** moves (so the tile it swaps with moves the opposite way). The empty cell swaps places with its neighbour in that direction.

`legal_moves(state)` returns the moves that stay inside the board, always in the order `"U"`, `"D"`, `"L"`, `"R"`.
`apply(state, move)` returns a new state; the old one is unchanged. Any other value, including a move that would leave the board, a lowercase letter, a longer string or a non-string, raises `engine.base.IllegalMoveError`.
A move followed by its opposite (`U` then `D`, `L` then `R`) restores the state.

## Win condition

`is_won(state)` is true exactly when the tiles are in the goal arrangement.

## Solvability

`is_solvable(state) -> bool` (a function in `rules.py`) tells whether the goal can be reached, by parity, without searching. Count the inversions (pairs of tiles, empty cell ignored, where a larger number comes before a smaller one in row-major order). With an **odd** width the state is solvable when the inversions are even. With an **even** width it is solvable when `inversions + (the empty cell's row counted from the bottom, bottom row = 1)` is odd. The goal state is solvable.

## Serialization

`serialize(state)` writes the level format (single spaces, `.` for the empty cell, rows joined by `\n`, no trailing newline). `deserialize(serialize(s)) == s` for every state, and `serialize(deserialize(text)) == text` for a valid level text with no trailing newline. `deserialize` raises `ValueError` for an invalid level.

## Class

`games/sliding_puzzle/rules.py` defines `SlidingGame(level_text: str)` (a subclass of `engine.base.Game`), the frozen dataclass `SlidingState` and `is_solvable`. `initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`games/sliding_puzzle/solver.py`:
- `Solution` is a frozen dataclass with one field `moves: str`, made of the letters `U D L R` (empty for an already solved level).
- `solve(level_text, max_states=200_000) -> Solution | None`: returns a solution with the **minimum number of moves**. It first checks `is_solvable`: an unsolvable level returns `None` immediately, without searching. Otherwise it uses `engine.search.shortest_path` on `SlidingGame` (ties follow `shortest_path`). It raises `ValueError` for an invalid level and lets `engine.search.SearchLimitError` through (so a hard 4x4 may raise it). Replaying the moves always ends in a won state.

## Levels (v1)

`games/sliding_puzzle/level_data/` holds `index.txt` and one `<name>.txt` per level. `index.txt` has one line per level, `<name> <min_moves>`, in play order; blank lines and lines starting with `#` are ignored.
`games/sliding_puzzle/levels.py` has the frozen dataclass `Level(name: str, text: str, min_moves: int)` and:
- `load_levels(directory: Path | None = None) -> list[Level]`: reads the pack (default: `level_data` next to `levels.py`); the level file text has its trailing newlines removed. It raises `ValueError` for: a line that is not `<name> <min_moves>`, a `name` with any character other than lowercase letters `a-z`, digits and `_`, a `min_moves` that is not plain ASCII digits or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index. Levels come back in index order.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `solve` and returns one problem string per bad level, in level order, each containing the level's name; an empty list means all fine. Problems: invalid text (contains `invalid`), unsolvable (`unsolvable`), search limit hit (`search limit`), solver minimum differs from `min_moves` (`min_moves`), already solved (`already solved`; then only this problem for that level).

## Playing in the terminal (v1)

`games/sliding_puzzle/session.py` has `Session(levels: list[Level])` (raises `ValueError` for an empty list). Attributes: `level_index: int` (0-based), `state: SlidingState`, `moves: int` (counted moves), `done: bool`. Each level starts with `moves == 0` and an empty undo history.

`handle_key(key: str) -> None`. The keys say which way a **tile** slides into the empty cell:

| key | effect |
|---|---|
| `w` or `UP` | the tile below the empty cell slides up (the empty cell moves `D`) |
| `s` or `DOWN` | the tile above the empty cell slides down (empty cell `U`) |
| `a` or `LEFT` | the tile to the right of the empty cell slides left (empty cell `R`) |
| `d` or `RIGHT` | the tile to the left of the empty cell slides right (empty cell `L`) |
| `u` | undo the last counted move: restore the state and subtract 1 from `moves`. Nothing happens if there is nothing to undo |
| `r` | restart the level: state, `moves` and history reset |
| `n` | only when the level is solved: go to the next level (reset as above). If it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

A slide that is not possible (nothing there to slide) is ignored and not counted. Slides are ignored when the level is solved. After `done` is set, every key is ignored.

`frame() -> str` returns exactly these lines joined by `\n`, no trailing newline:

```
Sliding puzzle - level {level_index + 1}/{number of levels}: {name}
{board rows}
Moves: {moves}  Best: {min_moves}
{status line, empty string when there is nothing to say}
Keys: wasd/arrows slide a tile, u undo, r restart, q quit
```

Each board cell is its number (or `.` for the empty cell) right-aligned in 3 characters; the cells of a row are joined without a separator and the row has no trailing spaces beyond that.
The status line is `Solved! Press n for the next level.` when the level is solved and it is not the last one, and `Solved the last level! Press n to finish.` when it is the last one. Otherwise it is empty.

`games/sliding_puzzle/__main__.py` is the thin real-keyboard entry point (like the other games: `make_key_reader`, `run`, quiet Ctrl-C). No game logic; not covered by tests.
