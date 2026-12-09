Math grid: rules (MathGridGame, MathGridState, evaluate_row, is_solvable)

Implement the "Interpretation of the request", "Level format (text)", "State", "Moves", "Win condition", "Solvability", "Serialization" and "Class" sections of `games/math_grid/GAME_SPEC.md`:

- `games/math_grid/__init__.py` (empty),
- `games/math_grid/rules.py`: the frozen dataclass `MathGridState`, the functions `evaluate_row(a, b, c, op1, op2)` and `is_solvable(state)`, and `MathGridGame(level_text)`, a subclass of `engine.base.Game`.

Pure standard library. Type hints (mypy strict), ruff clean. Rules and state do no I/O. Read the spec carefully. Details that are easy to miss:

- Level text: exactly 4 lines after ignoring a trailing newline and leading or trailing empty lines; an empty line between lines is invalid; cells separated by exactly one space; extra spaces, tabs and other characters are invalid (`ValueError`).
- Line 1 must be a permutation of `1 2 3 4`. In lines 2 to 4 the cells are `a b c r`: `a`, `b`, `c` are each one of `1 2 3 4` and pairwise different; `r` is a plain decimal integer with an optional leading `-`, no leading zeros, `0` is allowed, `-0` is invalid, `+5` is invalid, absolute value at most 99. Use plain ASCII digits only (no non-ASCII digits).
- The parser does not check solvability. `deserialize` gives all `ops` empty (`("", "")` for each of the 3 rows). `serialize` ignores `ops`, joins cells with single spaces and lines with `\n`, no trailing newline.
- A move is a tuple `(row, slot, op)`: `row` 0..2, `slot` 0..1, `op` one of `"+"`, `"-"`, `"*"`. `legal_moves` lists only moves whose `op` differs from the current content of the cell, ordered by row, then slot, then op in the order `+`, `-`, `*`. So 18 legal moves with all cells empty, 12 when all are filled.
- `apply` raises `IllegalMoveError` for anything not in `legal_moves(state)`: wrong tuple length, out-of-range row or slot, unknown op, an op equal to the current one, and values that are not tuples (`None`, lists, strings, ints). A `bool` is not a valid row or slot index.
- `evaluate_row` uses standard precedence: `*` before `+` and `-`; `+` and `-` left to right. `evaluate_row(1, 2, 4, "*", "-") == -2`, `evaluate_row(1, 2, 3, "+", "*") == 7`, `evaluate_row(4, 3, 2, "-", "*") == -2`.
- `is_won` is true only when all six operator cells are filled (none is `""`) and every row evaluates to its target.
- `is_solvable` checks directly the 9 operator pairs per row (no search): true exactly when each of the 3 rows has at least one pair that hits its target.
- The constructor raises `ValueError` for an invalid level; `initial_state()` is `deserialize(level_text)`.

## Files to write
- games/math_grid/__init__.py
- games/math_grid/rules.py

## Context files
- games/math_grid/GAME_SPEC.md
- engine/base.py

## Tests that must pass
- tests/games/math_grid/rules/test_rules.py
