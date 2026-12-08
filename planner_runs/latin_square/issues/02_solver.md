Latin square: solver (solve, Solution)

Implement the "Solver (v1)" section of `games/latin_square/GAME_SPEC.md` in `games/latin_square/solver.py`: the frozen dataclass `Solution(moves)` and `solve(level_text, max_states=200_000)`.

`games/lights_out/solver.py` is the same kind of module for another game and is shown only as a style reference. Do not import anything from `games.lights_out` or any other game.

Use `engine.search.shortest_path` on `LatinGame`. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- `Solution.moves` is a `tuple[tuple[int, int], ...]` of `(index, value)` moves (a tuple, not a list; each move a tuple of two ints), taken from the path returned by `shortest_path`.
- An already solved level returns `Solution(())` (empty tuple).
- An unsolvable level returns `None` (there is no solvability pre-check in this game: the search decides).
- `SearchLimitError` and `ValueError` (invalid level) are not caught: they pass through. Pass `max_states` on to the search.
- Replaying the moves always ends in a won state and `len(moves)` equals the number of empty cells.

## Files to write
- games/latin_square/solver.py

## Context files
- games/latin_square/GAME_SPEC.md
- games/latin_square/rules.py
- engine/search.py
- engine/base.py
- games/lights_out/solver.py

## Tests that must pass
- tests/games/latin_square/rules/test_solver.py
