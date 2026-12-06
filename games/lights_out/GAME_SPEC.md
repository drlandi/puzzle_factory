# Lights Out: rules specification (v1, human-approved by merging)

This file is the single source of truth. `tests/games/lights_out/` checks it. If code and this file disagree, the code is wrong.
Second game of the factory: it uses `engine/base.py`, `engine/search.py` and `engine/terminal.py` unchanged.

## Level format (text)

A rectangle of `0` (light off) and `1` (light on), one character per cell, rows separated by a newline.

Rules for a valid level (otherwise `ValueError`):
- 1 to 9 rows and 1 to 9 columns; every row has the same length; no other characters.
- A trailing newline and leading or trailing empty lines are ignored.
- Any pattern is valid, including all off (already won). Solvable or not is **not** checked by the parser.

Coordinates are `(row, column)`, 0-based, row 0 at the top.

## State

`LightsOutState` is an immutable (frozen) dataclass, hashable and comparable by value, with fields `height` (int), `width` (int) and `lit` (`frozenset[tuple[int, int]]`, the cells that are on).

## Moves

A move is a cell `(row, column)` as a tuple of two ints. Pressing it toggles that cell and its up, down, left and right neighbours that are inside the grid (cells outside the grid are ignored; the grid does not wrap).

`legal_moves(state)` returns **every** cell, in row-major order: `(0, 0), (0, 1), ..., (0, width-1), (1, 0), ...`. Every press is legal.
`apply(state, move)` returns a new state; the old state is unchanged. A move that is not a tuple of two ints inside the grid (including `bool`, negative numbers, or a cell outside the grid) raises `engine.base.IllegalMoveError`.
Pressing the same cell twice restores the state.

## Win condition

`is_won(state)` is true exactly when no light is on (`lit` is empty). A level that is already won at the start is valid.

## Serialization

`serialize(state)` writes the level format: `1` for a lit cell, `0` otherwise, rows joined by `\n`, no trailing newline. `deserialize(serialize(s)) == s` for every state, and for a valid level text with no trailing newline, `serialize(deserialize(text)) == text`. `deserialize` raises `ValueError` for an invalid level.

## Class

`games/lights_out/rules.py` defines `LightsOutGame(level_text: str)` (a subclass of `engine.base.Game`) and the frozen dataclass `LightsOutState`. `initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`games/lights_out/solver.py`:
- `Solution` is a frozen dataclass with one field `presses: tuple[tuple[int, int], ...]`.
- `solve(level_text, max_states=200_000) -> Solution | None`: solves with linear algebra over GF(2) (a system of equations, not a search), so boards up to 9x9 are instant. `max_states` is kept only so older callers still work and is **ignored**; `SearchLimitError` is never raised. Pressing a cell twice cancels, so a solution is a set of cells. It returns the solution with the **minimum number of presses**; among solutions of the same size, the one whose cells, listed in row-major order, form the smallest tuple. `presses` is always in row-major order. `None` if the level is unsolvable; an already-won level gives `Solution(presses=())`; `ValueError` for an invalid level. Replaying the presses on the level always ends in a won state.

## Levels (v1)

`games/lights_out/level_data/` holds `index.txt` and one `<name>.txt` per level. `index.txt` has one line per level, `<name> <min_presses>`, in play order; blank lines and lines starting with `#` are ignored.
`games/lights_out/levels.py` has the frozen dataclass `Level(name: str, text: str, min_presses: int)` and:
- `load_levels(directory: Path | None = None) -> list[Level]`: reads the pack (default: `level_data` next to `levels.py`); the level file text has its trailing newlines removed. It raises `ValueError` for: a line that is not `<name> <min_presses>`, a `name` with any character other than lowercase letters `a-z`, digits and `_`, a `min_presses` that is not plain ASCII digits or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index. Levels come back in index order.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `solve` and returns one problem string per bad level, in level order, each containing the level's name; an empty list means all fine. Problems: invalid text (contains `invalid`), unsolvable (`unsolvable`), solver minimum differs from `min_presses` (`min_presses`), already won (`already won`; then only this problem for that level).

## Playing in the terminal (v1)

`games/lights_out/session.py` has `Session(levels: list[Level])` (raises `ValueError` for an empty list). Attributes: `level_index: int` (0-based), `state: LightsOutState`, `cursor: tuple[int, int]`, `presses: int`, `done: bool`. Each level starts with `presses == 0`, `cursor == (0, 0)` and an empty undo history.

`handle_key(key: str) -> None`:

| key | effect |
|---|---|
| `w` `a` `s` `d` or `UP` `LEFT` `DOWN` `RIGHT` | move the cursor one cell up, left, down, right; it stops at the edges (no wrap). Not counted, not undoable. Cursor keys still work when the level is won |
| space | press the cell under the cursor: apply the move, add 1 to `presses`, store it for undo. Ignored if the level is already won |
| `u` | undo the last counted press: restore the state and subtract 1 from `presses`; the cursor does not move. Nothing happens if there is nothing to undo |
| `r` | restart the level: state, `presses`, history and cursor `(0, 0)` reset |
| `n` | only when the level is won: go to the next level (reset as above). If it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

After `done` is set, every key is ignored.

`frame() -> str` returns exactly these lines joined by `\n`, no trailing newline:

```
Lights Out - level {level_index + 1}/{number of levels}: {name}
{board rows}
Presses: {presses}  Best: {min_presses}
{status line, empty string when there is nothing to say}
Keys: wasd/arrows move cursor, space press, u undo, r restart, q quit
```

Each board cell takes 3 characters: `" O "` lit, `" . "` off; the cell under the cursor has brackets instead of the spaces: `"[O]"` or `"[.]"`. Cells of a row are joined without a separator.
The status line is `Solved! Press n for the next level.` when the level is won and it is not the last one, and `Solved the last level! Press n to finish.` when it is the last one. Otherwise it is empty.

`games/lights_out/__main__.py` is the thin real-keyboard entry point (like Sokoban's: `make_key_reader`, `run`, quiet Ctrl-C). No game logic; not covered by tests.
