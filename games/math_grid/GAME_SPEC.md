# Math grid (integer arithmetic rows): rules specification (v1)

This file is the single source of truth. Tests check it. If code and this file disagree, the code is wrong.
The game uses `engine/base.py`, `engine/search.py` and `engine/terminal.py` unchanged.

## Interpretation of the request (fixed choices)

The board is 4 x 4 cells. Row 1 (the top row) holds the four numbers 1, 2, 3, 4 in some order (the "number row"). Rows 2, 3 and 4 are the three puzzle rows. Each puzzle row is an expression `a op b op c = result`, written as a 4-cell row `a [op1] [op2] result`:
- cell 1 is the number `a`, cell 2 is the operator between `a` and `b`, cell 3 is the operator between `b` and `c`, and cell 4 is the target result.

Wait: the sentence's example `1 [2] [4] -2` means `1 * 2 - 4 = -2`. The player sees the numbers `1`, `2`, `4` and the result `-2`; the player must supply the two operators. So in a puzzle row the four cells are: `a`, `b`, `c` and the target result, and the two operators are the unknowns. This is the final reading used below.

The player's task: for each of the three puzzle rows choose the two operators (each `+`, `-` or `*`, no division) so that evaluating the expression with normal precedence (`*` before `+` and `-`, then left to right) gives the target result in cell 4. The first row (1 to 4 in some order) is a reference row: it is shown and never changes, and every puzzle row uses three distinct numbers taken from it (see Level format).

## Level format (text)

A level is exactly 4 lines. Cells of a row are separated by **exactly one space**.
- Line 1: the numbers 1, 2, 3, 4, each exactly once, in any order (the number row).
- Lines 2 to 4: each line has 4 cells `a b c r`. `a`, `b`, `c` are three different digits from the set `1 2 3 4`. `r` is the target: an integer in plain decimal, with an optional leading `-` and no leading zeros (`0` is allowed, `-0` is invalid, `+5` is invalid). The absolute value of `r` is at most 99.

Rules for a valid level (otherwise `ValueError`):
- exactly 4 lines after ignoring a trailing newline and leading or trailing empty lines; an empty line between lines is invalid;
- every line has exactly 4 cells separated by single spaces; no other characters, no extra spaces, no tabs;
- line 1 is a permutation of 1 2 3 4;
- in lines 2 to 4, `a`, `b`, `c` are each one of 1 2 3 4 and pairwise different, and `r` follows the integer rule above.

Solvable or not is **not** checked by the parser. The three puzzle rows are independent: the operators chosen for one row do not constrain another row.

## State

`MathGridState` is an immutable (frozen) dataclass, hashable and comparable by value, with fields:
- `numbers: tuple[int, ...]` of length 4, the number row (line 1);
- `rows: tuple[tuple[int, int, int, int], ...]` of length 3, each `(a, b, c, r)`;
- `ops: tuple[tuple[str, str], ...]` of length 3: for puzzle row `i`, `(op1, op2)` where each is one of `"+"`, `"-"`, `"*"` or `""` (empty, not yet chosen). The initial state has every operator `""`.

## Moves

A move is a tuple `(row, slot, op)` with `row` in 0..2 (puzzle row), `slot` in 0..1 (0 = operator between `a` and `b`, 1 = operator between `b` and `c`) and `op` in `"+"`, `"-"`, `"*"`. It sets that operator cell to `op`, replacing what was there.

`legal_moves(state)` returns all moves whose `op` differs from the current content of that cell, ordered by row, then slot, then op in the order `"+"`, `"-"`, `"*"`. (So with all cells empty there are 18 legal moves; with all cells filled there are 12.)
`apply(state, move)` returns a new state. A move that is not in `legal_moves(state)` (wrong tuple shape, out-of-range row or slot, unknown op, non-tuple, or an op equal to the current one) raises `engine.base.IllegalMoveError`.

## Win condition

`is_won(state)` is true exactly when all six operator cells are filled and every puzzle row evaluates to its target `r`.

Evaluation of a row with operators `op1`, `op2` is the integer value of `a op1 b op2 c` with standard precedence: `*` binds tighter than `+` and `-`; `+` and `-` are applied left to right. Helper `evaluate_row(a, b, c, op1, op2) -> int` in `rules.py` implements this. Examples: `evaluate_row(1, 2, 4, "*", "-") == -2`; `evaluate_row(1, 2, 3, "+", "*") == 7`; `evaluate_row(4, 3, 2, "-", "*") == -2`.

## Solvability

A level is solvable exactly when each of the three puzzle rows has at least one operator pair in `{+, -, *} x {+, -, *}` that evaluates to its target. Helper `is_solvable(state) -> bool` in `rules.py` checks this directly over the 9 pairs per row (no search).

## Serialization

`serialize(state)` writes the level format for the **puzzle**, ignoring `ops`: line 1 is the number row, lines 2 to 4 are `a b c r`, cells joined by single spaces, lines joined by `\n`, no trailing newline. `deserialize(text)` returns a state with all `ops` empty. `serialize(deserialize(text)) == text` for a valid level text with no trailing newline. `deserialize` raises `ValueError` for an invalid level. (A state with filled operators is not round-tripped; only the initial states are.)

## Class

`games/math_grid/rules.py` defines the frozen dataclass `MathGridState`, `MathGridGame(level_text: str)` (a subclass of `engine.base.Game`), `evaluate_row` and `is_solvable`. `initial_state()` is `deserialize(level_text)`. The constructor raises `ValueError` for an invalid level.

## Solver (v1)

`games/math_grid/solver.py`:
- `Solution` is a frozen dataclass with one field `moves: tuple[tuple[int, int, str], ...]` (moves in the order they are played; empty for a level that is already solved, which cannot happen from the initial state since operators start empty, so the tuple is never empty for a solvable level).
- `solve(level_text, max_states=200_000) -> Solution | None`: it checks `is_solvable` first; an unsolvable level returns `None` without searching. Otherwise the minimum number of moves is always 6 (each of the six operator cells must be set at least once, and one move per cell is enough). The solver returns the solution built directly: for each row in order 0..2, for each row the first operator pair that evaluates to the target in the order of pairs `("+","+"), ("+","-"), ("+","*"), ("-","+"), ("-","-"), ("-","*"), ("*","+"), ("*","-"), ("*","*")`, emitting the moves `(row, 0, op1)` then `(row, 1, op2)`. This is the tie rule for equal solutions. It raises `ValueError` for an invalid level. It never raises `SearchLimitError` (it does not search; `max_states` is accepted and ignored). Replaying the moves from the initial state always ends in a won state.

## Levels (v1)

`games/math_grid/level_data/` holds `index.txt` and one `<name>.txt` per level. `index.txt` has one line per level, `<name> <min_moves>`, in play order; blank lines and lines starting with `#` are ignored. Because the minimum is always 6 for a solvable level, every `min_moves` is `6`. The pack has 6 levels with names `first`, `second`, `third`, `fourth`, `fifth`, `sixth`, with increasing difficulty: in the first level every target has a unique operator pair, and in later levels targets use more multiplication, negative results and rows where more than one pair works (any one works).

`games/math_grid/levels.py` has the frozen dataclass `Level(name: str, text: str, min_moves: int)` and:
- `load_levels(directory: Path | None = None) -> list[Level]`: reads the pack (default: `level_data` next to `levels.py`); the level file text has its trailing newlines removed. It raises `ValueError` for: a line that is not `<name> <min_moves>`, a `name` with any character other than lowercase letters `a-z`, digits and `_`, a `min_moves` that is not plain ASCII digits or is below 1, a duplicate name, an index entry whose `.txt` file is missing, and a `.txt` file in the directory that is not listed in the index. Levels come back in index order.
- `check_levels(levels, max_states=200_000) -> list[str]`: proves each level with `solve` and returns one problem string per bad level, in level order, each containing the level's name; an empty list means all fine. Problems: invalid text (contains `invalid`), unsolvable (`unsolvable`), search limit hit (`search limit`, kept for interface uniformity; it never occurs here), solver minimum differs from `min_moves` (`min_moves`), already solved (`already solved`; kept for uniformity; never occurs because operators start empty). A level has one problem string at most.

## Playing in the terminal (v1)

`games/math_grid/session.py` has `Session(levels: list[Level])` (raises `ValueError` for an empty list). Attributes: `level_index: int` (0-based), `state: MathGridState`, `moves: int` (counted moves), `done: bool`. Each level starts with `moves == 0`, an empty undo history and the cursor at row 0, slot 0 (`cursor_row`, `cursor_slot` attributes).

The player moves a cursor over the six operator cells and types an operator.

`handle_key(key: str) -> None`:

| key | effect |
|---|---|
| `UP` or `w` | cursor row decreases by 1 (stops at 0) |
| `DOWN` or `s` | cursor row increases by 1 (stops at 2) |
| `LEFT` or `a` | cursor slot becomes 0 |
| `RIGHT` or `d` | cursor slot becomes 1 |
| `+` | set the operator at the cursor to `+` |
| `-` | set the operator at the cursor to `-` |
| `*` | set the operator at the cursor to `*` |
| `x` | clear the operator at the cursor (back to empty) |
| `u` | undo the last counted move: restore the previous operators and subtract 1 from `moves`; nothing happens if there is nothing to undo |
| `r` | restart the level: state, `moves`, history and cursor reset |
| `n` | only when the level is solved: go to the next level (reset as above); if it was the last level, set `done` instead |
| `q` | set `done` |
| anything else | ignored |

Setting an operator that is already there, or clearing an empty cell, is ignored and not counted. Setting or clearing changes the state and counts as one move; setting uses the game's `apply`, clearing restores the cell to `""` directly in the session (history holds previous states). Operator edits are ignored when the level is solved; cursor keys still move. After `done` is set, every key is ignored. After a successful operator edit the cursor does not move.

`frame() -> str` returns exactly these lines joined by `\n`, no trailing newline:

```
Math grid - level {level_index + 1}/{number of levels}: {name}
{number row}
{puzzle row 1}
{puzzle row 2}
{puzzle row 3}
Moves: {moves}  Best: {min_moves}
{status line, empty string when there is nothing to say}
Keys: w/s a/d or arrows move, + - * set, x clear, u undo, r restart, q quit
```

Layout: every cell is drawn as `[` + content centered... exactly as follows. The number row is the four numbers, each formatted as `{n:^5}` and joined with no separator, so each cell is 5 characters wide. Each puzzle row is built from: `{a:^5}`, operator cell 1, `{b:^5}`, operator cell 2, `{c:^5}`, `=`, `{r:^5}`, all joined with no separator and with trailing spaces removed (rstrip). An operator cell is `[ + ]`-style: the operator (or `_` when empty) between `[ ` and ` ]`, i.e. `[ + ]`, `[ _ ]` (5 characters). When the cursor is on that cell, it is drawn with `>` and `<` instead of the brackets: `> + <`, `> _ <`. Example row for `1 2 4 -2` with `*` and `-` chosen and the cursor on the first operator: `  1  > * <  2  [ - ]  4  =  -2` (this line is only illustrative of widths; the rules above are authoritative, including that `{r:^5}` for `-2` is `" -2  "`, which the rstrip trims at the end).
The status line is `Solved! Press n for the next level.` when the level is solved and it is not the last one, and `Solved the last level! Press n to finish.` when it is the last one. Otherwise it is empty.

`games/math_grid/__main__.py` is the thin real-keyboard entry point (like the other games: `make_key_reader`, `run`, quiet Ctrl-C). No game logic; not covered by tests.
