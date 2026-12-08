Latin square: rules (LatinGame, LatinState, conflicts, count_solutions)

Implement the "Level format", "State", "Moves", "Win condition", "Other rules: conflicts and solution count", "Serialization" and "Class" sections of `games/latin_square/GAME_SPEC.md`:

- `games/latin_square/__init__.py` (empty),
- `games/latin_square/rules.py`: the frozen dataclass `LatinState`, the class `LatinGame(level_text)` (a subclass of `engine.base.Game`), and the functions `conflicts(state)` and `count_solutions(level_text, limit=2)`.

Pure standard library. Type hints (mypy strict), ruff clean. Rules and state do no I/O. Read the spec carefully. Details that are easy to miss:

- A move is a tuple `(index, value)`. Legal only if: it is a tuple of exactly two ints (`bool` is NOT accepted, so `(True, 1)` and `(0, True)` are illegal; lists, strings, `None`, 3-tuples are illegal), `0 <= index <= 15`, `1 <= value <= 4`, `givens[index] == 0`, and `cells[index] != value`. Everything else raises `IllegalMoveError` in `apply`.
- Mistakes are allowed: a move that creates a duplicate in a row or column is legal. Overwriting a non-given cell that holds another number is legal. There is no erase move (value 0 is illegal).
- `legal_moves` is sorted by `index` ascending, then `value` ascending. `apply` changes only `cells[index]`; `givens` and the old state stay unchanged.
- Level text: exactly 4 rows of exactly 4 characters from `1234.`. Leading and trailing empty lines are ignored (a trailing newline is fine); an empty line between rows is invalid; spaces, other characters and trailing spaces are invalid (`ValueError`). The parser does not check consistency of the givens or solvability.
- `givens` and `cells` are 16-tuples, row-major; `givens` uses `0` for non-given cells; in `deserialize` every non-`.` character is both a given and a cell value.
- `is_won`: no cell is 0 AND every row and every column contains 1, 2, 3, 4 exactly once.
- `conflicts` returns a `frozenset[int]`: indices of non-zero cells that share their value with another cell in the same row or column; both cells of a clashing pair are included; empty cells never are.
- `count_solutions(level_text, limit=2)`: counts complete valid grids consistent with the givens, stops as soon as the count reaches `limit`, raises `ValueError` for invalid text, returns 0 for inconsistent givens.
- `serialize`: 4 lines joined by `\n`, no trailing newline, digit of `cells[i]` or `.`. `deserialize` raises `ValueError` for an invalid level. The `LatinGame` constructor raises `ValueError` for an invalid level; `initial_state()` is `deserialize(level_text)`.

## Files to write
- games/latin_square/__init__.py
- games/latin_square/rules.py

## Context files
- games/latin_square/GAME_SPEC.md
- engine/base.py

## Tests that must pass
- tests/games/latin_square/rules/test_rules.py
