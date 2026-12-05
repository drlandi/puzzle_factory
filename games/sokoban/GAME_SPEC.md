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

`serialize(state)` writes the level format above, choosing each cell only from the state: a player standing on a goal is `+`, a box standing on a goal is `*`, a goal with nothing on it is `.`: every row has exactly `width` characters, rows joined by `\n`, no trailing newline. `deserialize(serialize(s)) == s` for every state, and for a level text that is rectangular and has no trailing newline, `serialize(deserialize(text)) == text`.

## Class

`games/sokoban/rules.py` defines `SokobanGame(level_text: str)` (a subclass of `engine.base.Game`), plus the frozen dataclass `SokobanState`. `SokobanGame.initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`engine/search.py` provides the generic search; `games/sokoban/solver.py` uses it for Sokoban.

- `engine.search.shortest_path(game, max_states=200_000)` does a breadth-first search over `game.legal_moves` / `game.apply` from `game.initial_state()` and returns a **shortest** list of moves that reaches a state with `is_won` true. An already-won start returns `[]`. If the search finishes without reaching a won state it returns `None` (proven unsolvable). If more than `max_states` distinct states have been reached before it can decide, it raises `engine.search.SearchLimitError`. States must be hashable. Moves are tried in the order given by `legal_moves`, and among several shortest paths the one found first in that order is returned (so ties are deterministic). `SearchLimitError` is a subclass of `RuntimeError`. A state counts as reached when it is first put in the queue, and the start state counts. Each distinct state is counted once, including the start state even when a later move returns to it.
- `games.sokoban.solver.solve(level_text, max_states=200_000)` returns `Solution(moves, pushes)` or `None`. `Solution` is a frozen dataclass: `moves` is a string of `U/D/L/R` with the **minimum number of moves**, `pushes` is how many of those moves pushed a box. It raises `ValueError` for an invalid level and lets `SearchLimitError` through. (SPEC.md asks for minimum *pushes*; v1 minimises *moves*, which is simpler to prove. Minimum pushes is a later issue.)
- Both are pure: no I/O, no randomness, same input gives the same output.

## Levels (v1)

A level is **shipped** only if the solver proves it solvable and its minimum number of moves is recorded
(SPEC.md section 4). The shipped levels live in `games/sokoban/level_data/`:

- one `<name>.txt` file per level, containing the level text in the format above (names: lowercase letters, digits, `_`);
- `index.txt`: one line per level, `<name> <min_moves>`, in the order the levels are played. Blank lines and lines starting with `#` are ignored.

`games/sokoban/levels.py` provides:

- `Level`: frozen dataclass with `name: str`, `text: str` (the file content with trailing newlines removed) and `min_moves: int`.
- `load_levels(directory: Path | None = None) -> list[Level]`: reads `index.txt` and the level files from `directory` (default: `level_data` next to `levels.py`) and returns the levels in index order. It raises `ValueError` for: a line that is not `<name> <min_moves>`, a `name` with any character other than lowercase letters `a-z`, digits and `_` (so no capitals, dots, slashes or `..`), a `min_moves` that is not plain ASCII digits (no sign, no other digits) or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `games.sokoban.solver.solve` and returns one problem string per bad level, each containing the level's name; an empty list means every level is fine. Problems: the text is invalid (string contains `invalid`), the level is unsolvable (contains `unsolvable`), the search limit was hit (contains `search limit`), or the solver's minimum differs from `min_moves` (contains `min_moves`). A level that is already won (minimum 0) is also a problem (contains `already won`); for it only the `already won` problem is returned, not also a `min_moves` one. Problems come in the same order as the levels.

## Playing in the terminal (v1)

Three small pieces. The first two are pure and fully tested; the third touches the real keyboard and screen and is tried by hand.

### `games/sokoban/session.py`: `Session`

`Session(levels: list[Level])` (raises `ValueError` for an empty list) plays the levels in order. Attributes: `level_index: int` (0-based), `state: SokobanState`, `moves: int`, `pushes: int`, `done: bool`.
Each level starts with `moves == 0`, `pushes == 0` and an empty undo history.

`handle_key(key: str) -> None`:

| key | effect |
|---|---|
| `w` `a` `s` `d` or `UP` `LEFT` `DOWN` `RIGHT` | try the move `U` `L` `D` `R`. Ignored (nothing changes, nothing counted) if illegal or if the level is already won. A legal move adds 1 to `moves`, and 1 to `pushes` if a box moved, and is stored for undo |
| `u` | undo the last counted move: restore the state and subtract it from `moves` (and `pushes` if it was a push). Nothing happens if there is nothing to undo |
| `r` | restart the current level (state, counters and history reset) |
| `n` | only when the current level is won: go to the next level (reset as above). If it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

After `done` is set, every key is ignored.

`frame() -> str` returns exactly these lines joined by `\n`, with no trailing newline:

```
Sokoban - level {level_index + 1}/{number of levels}: {name}
{serialize(state), the board rows}
Moves: {moves}  Pushes: {pushes}  Best: {min_moves}
{status line, empty string when there is nothing to say}
Keys: wasd/arrows move, u undo, r restart, q quit
```

The status line is `Solved! Press n for the next level.` when the level is won and it is not the last one, and `Solved the last level! Press n to finish.` when it is the last one. Otherwise it is empty (the line stays, so frames always have the same number of lines apart from the board).

### `engine/terminal.py`

- `read_key(read_char: Callable[[], str]) -> str`: reads one key. `""` from `read_char` means end of input and raises `EOFError`. `"\x1b"` followed by `"["` and one of `A B C D` returns `UP`, `DOWN`, `RIGHT`, `LEFT`; an escape that is not followed by `[` and a letter returns `"ESC"`; `"\x03"` (Ctrl-C) returns `"q"`; any other character is returned as it is.
- `make_key_reader(read_char: Callable[[], str]) -> Callable[[], str]` returns a function that gives one key per call, like `read_key`, but never loses a character: when `"\x1b"` is followed by a character other than `[`, the call returns `"ESC"` and the **next** call starts from that character, as if it had just been typed (so `"\x1b\x1b[B"` gives `ESC` then `DOWN`); end of input is not put back. A bracket sequence that is not an arrow (`"\x1b[Z"`) still returns `"ESC"` and is consumed whole. Everything else behaves as in `read_key`, including `EOFError` and Ctrl-C returning `"q"`. `python -m games.sokoban` uses it.
- Ctrl-C while playing (a real interrupt signal, not the character) ends the game quietly: no traceback, exit status 0, terminal settings restored.
- `run(session, read_key, write) -> None` where `session` has `handle_key(str)`, `frame() -> str` and `done: bool` (a `Protocol` named `Playable`), `read_key: Callable[[], str]`, `write: Callable[[str], None]`. It calls `write(CLEAR + session.frame() + "\n")` once at the start and once after every key it handles, and stops as soon as `session.done` is true or `read_key` raises `EOFError`. `CLEAR` is the module constant `"\x1b[2J\x1b[H"`.

### `games/sokoban/__main__.py`

`python -m games.sokoban` runs `engine.terminal.run` on a `Session(load_levels())`, reading single keys from the real terminal in cbreak mode (`tty.setcbreak`, restored in a `finally`) and writing to `sys.stdout` (flushed). If stdin is not a terminal it prints a short message to stderr and exits with status 1. It contains no game logic. It is not covered by tests: the human plays it.
