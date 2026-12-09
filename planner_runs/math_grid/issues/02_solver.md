Math grid: solver (solve, Solution)

Implement the "Solver (v1)" section of `games/math_grid/GAME_SPEC.md` in `games/math_grid/solver.py`: the frozen dataclass `Solution(moves)` and `solve(level_text, max_states=200_000)`.

`games/lights_out/solver.py` is the same kind of module for another game and is shown only as a style reference. Do not import anything from `games.lights_out` or `games.sokoban`.

Use `games.math_grid.rules` (`MathGridGame`, `evaluate_row`, `is_solvable`). This solver does NOT search: it builds the answer directly. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- `Solution.moves` is a `tuple[tuple[int, int, str], ...]` (a tuple of `(row, slot, op)` tuples), not a string and not a list.
- Check `is_solvable` FIRST: an unsolvable level returns `None` without doing anything else (`max_states` is accepted and ignored, so a test with `max_states=1` still gets the normal answer for solvable levels).
- An invalid level raises `ValueError` (not caught).
- For each row in order 0, 1, 2, take the FIRST operator pair that evaluates to the target, in this order of pairs: `("+","+"), ("+","-"), ("+","*"), ("-","+"), ("-","-"), ("-","*"), ("*","+"), ("*","-"), ("*","*")`. Emit `(row, 0, op1)` then `(row, 1, op2)`. So a solution always has exactly 6 moves, ordered row by row, slot 0 before slot 1.
- Replaying the moves with `MathGridGame.apply` from the initial state ends in a won state.
- Never raises `SearchLimitError`.

## Files to write
- games/math_grid/solver.py

## Context files
- games/math_grid/GAME_SPEC.md
- games/math_grid/rules.py
- engine/base.py

## Tests that must pass
- tests/games/math_grid/rules/test_solver.py
