Latin square: levels (Level, load_levels, check_levels)

Implement the "Levels (v1)" section of `games/latin_square/GAME_SPEC.md` in `games/latin_square/levels.py`: the frozen dataclass `Level(name, text, min_moves)`, `load_levels` and `check_levels`. The level files already exist in `games/latin_square/level_data/`.

`games/lights_out/levels.py` does the same job for another game and is shown only as a style reference. Do not import anything from `games.lights_out`, `games.sokoban` or `games.sliding_puzzle`. Names differ (`min_moves`, not `min_presses`) and so do the problem texts: use exactly the words the spec lists (`invalid`, `already solved`, `unsolvable`, `not unique`, `search limit`, `min_moves`).

Use `games.latin_square.solver.solve`, `games.latin_square.rules.count_solutions` and `engine.search.SearchLimitError`. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- Index line: exactly two words, `<name> <min_moves>`. `name` only `a-z`, digits and `_` (no capitals, no `-`, no `.`, no non-ASCII). `min_moves` only plain ASCII digits (`0-9`, no sign, no `.`, no non-ASCII digits) and at least 1.
- Duplicate names, a missing `.txt` file, and a `.txt` file in the folder that is not in the index (other than `index.txt`) are all `ValueError`.
- Level text has its trailing newlines removed. Blank lines and lines starting with `#` in the index are ignored. Levels come back in index order.
- `check_levels`: one problem string per bad level, in level order, each containing the level name. Check order per level, reporting only the first that applies: invalid (`invalid`), already solved (`already solved`), unsolvable (`unsolvable`: `solve` returns `None`, or `count_solutions(text, 2) == 0`), not unique (`not unique`: `count_solutions(text, 2) == 2`; the word `unsolvable` must NOT appear), search limit (`search limit`), `len(solution.moves) != min_moves` (`min_moves`).
- An already solved level (no empty cell) gets only the `already solved` problem.

## Files to write
- games/latin_square/levels.py

## Context files
- games/latin_square/GAME_SPEC.md
- games/latin_square/rules.py
- games/latin_square/solver.py
- games/latin_square/level_data/index.txt
- games/lights_out/levels.py

## Tests that must pass
- tests/games/latin_square/rules/test_levels.py
