Math grid: levels (Level, load_levels, check_levels)

Implement the "Levels (v1)" section of `games/math_grid/GAME_SPEC.md` in `games/math_grid/levels.py`: the frozen dataclass `Level(name, text, min_moves)`, `load_levels` and `check_levels`. The level files already exist in `games/math_grid/level_data/`.

`games/lights_out/levels.py` does the same job for another game and is shown only as a style reference. Do not import anything from `games.lights_out` or `games.sokoban`. Names differ (`min_moves`, not `min_presses`) and so do the problem texts: use exactly the words the spec lists (`invalid`, `unsolvable`, `search limit`, `min_moves`, `already solved`).

Use `games.math_grid.solver.solve` and `games.math_grid.rules`. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- Index line: exactly two words, `<name> <min_moves>`. `name` only `a-z`, digits and `_` (so no capitals, no `-`, no `.`, no non-ASCII). `min_moves` only plain ASCII digits (`0-9`, no sign, no `.`, no non-ASCII digits) and at least 1.
- Duplicate names, a missing `.txt` file, and a `.txt` file in the folder that is not in the index (other than `index.txt`) are all `ValueError`.
- Level text has its trailing newlines removed. Blank lines and lines starting with `#` in the index are ignored. Levels come back in index order. Default directory is `level_data` next to `levels.py`.
- `check_levels`: one problem string per bad level at most, in level order, each containing the level name. Problems: invalid text (`invalid`), unsolvable (`unsolvable`), solver minimum (the length of `Solution.moves`) differs from `min_moves` (`min_moves`). The `search limit` and `already solved` problems are kept for uniformity but never occur; do not worry about them beyond not crashing (a `SearchLimitError` from `solve` may be turned into a `search limit` problem if you wish).
- `solve` returns `None` for an unsolvable level and raises `ValueError` for an invalid one; `check_levels` must turn these into problem strings, not let them pass.

## Files to write
- games/math_grid/levels.py

## Context files
- games/math_grid/GAME_SPEC.md
- games/math_grid/rules.py
- games/math_grid/solver.py
- games/math_grid/level_data/index.txt
- games/lights_out/levels.py

## Tests that must pass
- tests/games/math_grid/rules/test_levels.py
