Latin square: solver (solve, Solution)

Implement the "Solver (v1)" section of `games/latin_square/GAME_SPEC.md` in `games/latin_square/solver.py`: the frozen dataclass `Solution(moves)` and `solve(level_text, max_states=200_000)`.

`games/lights_out/solver.py` is the same kind of module for another game and is shown only as a style reference. Do not import anything from `games.lights_out`, `games.sokoban` or `games.sliding_puzzle`.

Use `games.latin_square.rules` (parsing and helpers). This solver does NOT use `engine.search.shortest_path`; it is plain backtracking. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- `Solution.moves` is a `tuple[tuple[int, int], ...]`: one `(index, value)` per empty cell of the level, in index ascending order. An already solved level (no empty cells) returns `Solution(())`.
- Backtrack over the empty cells in index order, trying values 1 to 4 in ascending order, so for a level with several solutions the result is the lexicographically smallest grid.
- `max_states` counts every value placement tried (each cell/value attempt). If the count exceeds `max_states`, raise `engine.search.SearchLimitError`.
- Inconsistent givens or no completion: return `None`. Invalid level text: `ValueError` (not caught). `SearchLimitError` is not caught.
- Replaying the moves from the initial state must end in a won state.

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
