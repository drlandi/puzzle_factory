# Sokoban: rules specification (v1, human-approved by merging)

This file is the single source of truth for the rules. `tests/games/sokoban/rules/test_rules.py` checks it.
If code and this file disagree, the code is wrong.

## Level format (text)

One character per cell, rows separated by a newline:

| char | meaning |
|---|---|
| `#` | wall |
| space | empty floor |
| `@` | player on floor |
| `+` | player standing on a goal |
| `$` | box on floor |
| `*` | box standing on a goal |
| `.` | empty goal |

Rules for a valid level (otherwise `ValueError`):
- exactly one player (`@` or `+`);
- at least one box, and **number of boxes == number of goals** (`*` and `+` count as a box/goal where they apply: `*` is one box and one goal, `+` is one goal);
- no other characters. Rows may have different lengths: a shorter row is padded on the right with walls up to the longest row, so every state is a full rectangle.
- A trailing newline and leading or trailing empty lines are ignored. Leading spaces in a row are part of the row.

Coordinates are `(row, column)`, 0-based, row 0 at the top, column 0 at the left of the longest-row grid.

## State

`State` is an immutable (frozen) dataclass, hashable and comparable by value, with these fields:
`walls`, `goals`, `boxes` (each `frozenset[tuple[int, int]]`), `player` (`tuple[int, int]`), `height` and `width` (ints, number of rows and length of the longest row).
`walls` holds the `#` cells, including the padding walls added to short rows. Cells outside the `height` x `width` rectangle are outside the grid.

## Moves

A move is one of the strings `"U"`, `"D"`, `"L"`, `"R"` (up = row - 1, down = row + 1, left = column - 1, right = column + 1).
The target cell is the cell next to the player in that direction.

1. If the target is a wall or outside the grid: the move is illegal.
2. If the target has no box: the player walks there.
3. If the target has a box, the box is pushed to the cell beyond it (same direction), and the player takes the target cell. This is legal only if the cell beyond is inside the grid, not a wall and has no other box. Otherwise the move is illegal.
4. Boxes are never pulled. The player never swaps places with a box. Only one box can be pushed at a time.

Goals are not obstacles: players and boxes may stand on them and leave them freely.

`legal_moves(state)` returns the legal moves in the fixed order `U, D, L, R`.
`apply(state, move)` returns a new state; the old state is unchanged. An illegal move (including any string other than the four letters) raises `engine.base.IllegalMoveError`.

## Win condition

`is_won(state)` is true exactly when every box stands on a goal (`boxes == goals`). The player's position does not matter. A level that is already won at the start is valid.

## Serialization

`serialize(state)` writes the level format above: every row has exactly `width` characters, rows joined by `\n`, no trailing newline. `deserialize(serialize(s)) == s` for every state, and for a level text that is rectangular and has no trailing newline, `serialize(deserialize(text)) == text`.

## Class

`games/sokoban/rules.py` defines `SokobanGame(level_text: str)` (a subclass of `engine.base.Game`), plus the frozen dataclass `SokobanState`. `SokobanGame.initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`engine/search.py` provides the generic search; `games/sokoban/solver.py` uses it for Sokoban.

- `engine.search.shortest_path(game, max_states=200_000)` does a breadth-first search over `game.legal_moves` / `game.apply` from `game.initial_state()` and returns a **shortest** list of moves that reaches a state with `is_won` true. An already-won start returns `[]`. If the search finishes without reaching a won state it returns `None` (proven unsolvable). If more than `max_states` distinct states have been reached before it can decide, it raises `engine.search.SearchLimitError`. States must be hashable. Moves are tried in the order given by `legal_moves`.
- `games.sokoban.solver.solve(level_text, max_states=200_000)` returns `Solution(moves, pushes)` or `None`. `Solution` is a frozen dataclass: `moves` is a string of `U/D/L/R` with the **minimum number of moves**, `pushes` is how many of those moves pushed a box. It raises `ValueError` for an invalid level and lets `SearchLimitError` through. (SPEC.md asks for minimum *pushes*; v1 minimises *moves*, which is simpler to prove. Minimum pushes is a later issue.)
- Both are pure: no I/O, no randomness, same input gives the same output.

## Levels (v1)

A level is **shipped** only if the solver proves it solvable and its minimum number of moves is recorded
(SPEC.md section 4). The shipped levels live in `games/sokoban/level_data/`:

- one `<name>.txt` file per level, containing the level text in the format above (names: lowercase letters, digits, `_`);
- `index.txt`: one line per level, `<name> <min_moves>`, in the order the levels are played. Blank lines and lines starting with `#` are ignored.

`games/sokoban/levels.py` provides:

- `Level`: frozen dataclass with `name: str`, `text: str` (the file content with trailing newlines removed) and `min_moves: int`.
- `load_levels(directory: Path | None = None) -> list[Level]`: reads `index.txt` and the level files from `directory` (default: `level_data` next to `levels.py`) and returns the levels in index order. It raises `ValueError` for: a line that is not `<name> <integer >= 1>`, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `games.sokoban.solver.solve` and returns one problem string per bad level, each containing the level's name; an empty list means every level is fine. Problems: the text is invalid (string contains `invalid`), the level is unsolvable (contains `unsolvable`), the search limit was hit (contains `search limit`), or the solver's minimum differs from `min_moves` (contains `min_moves`). A level that is already won (minimum 0) is also a problem (contains `already won`).
