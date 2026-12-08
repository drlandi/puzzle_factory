Latin square: rules (LatinGame, LatinState, candidates)

Implement the "Level format", "State", "Moves", "Win condition", "Solvability (dead ends)", "Serialization" and "Class" sections of `games/latin_square/GAME_SPEC.md`:

- `games/latin_square/__init__.py` (empty),
- `games/latin_square/rules.py`: the frozen dataclass `LatinState`, the helper `candidates(state, index)` and `LatinGame(level_text)`, a subclass of `engine.base.Game`.

Pure standard library. Type hints (mypy strict), ruff clean. Rules and state do no I/O. Read the spec carefully. Details that are easy to miss:

- A move is a tuple `(index, value)` of two ints: `index` in `0..15` (row-major), `value` in `1..4`. `bool` is NOT accepted for either int (`True` is an int in Python, reject it explicitly). A tuple of another length, a list, a string or any non-tuple is not legal.
- A move is legal only if the cell is not fixed, the cell is empty (`0`), and `value` appears neither in the same row nor in the same column. A filled cell can never be overwritten.
- `apply` raises `IllegalMoveError` for any illegal move (including malformed ones such as `None`, lists, 3-tuples, floats) and returns a new state; the old state is unchanged.
- `legal_moves` is sorted by `index` ascending, then `value` ascending. A cell with no allowed value contributes nothing; `legal_moves` can be empty while the level is not won.
- `candidates(state, index)` returns the allowed values ascending (empty list for a fixed or filled cell); it raises `ValueError` if `index` is not an int in `0..15` (bool also rejected).
- Level text: exactly 4 lines of exactly 4 characters, NO separators. Allowed characters are only `1`, `2`, `3`, `4` and `.`. Spaces, tabs, `0`, other digits and letters are invalid (`ValueError`). Leading and trailing empty lines are ignored; an empty line between rows is invalid. The parser rejects a repeated number in the same row or the same column. The parser does NOT check solvability; a fully filled valid level is valid text.
- `cells` uses `0` for an empty cell, row-major, length 16. `fixed` is `True` exactly for the cells that were digits in the level text.
- `is_won` is true exactly when no cell is `0`.
- `serialize` gives 4 lines of 4 characters joined by `\n`, no trailing newline, digits for all filled cells (fixed or not) and `.` for empty. `deserialize` makes every non-empty cell fixed. `initial_state()` is `deserialize(level_text)`; the constructor raises `ValueError` for an invalid level.

## Files to write
- games/latin_square/__init__.py
- games/latin_square/rules.py

## Context files
- games/latin_square/GAME_SPEC.md
- engine/base.py

## Tests that must pass
- tests/games/latin_square/rules/test_rules.py
