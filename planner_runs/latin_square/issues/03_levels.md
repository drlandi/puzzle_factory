Latin square: levels (Level, load_levels, check_levels)

Implement the "Levels (v1)" section of `games/latin_square/GAME_SPEC.md` in `games/latin_square/levels.py`: the frozen dataclass `Level(name, text, min_moves)`, `load_levels` and `check_levels`. The level files already exist in `games/latin_square/level_data/`.

`games/lights_out/levels.py` does the same job for another game and is shown only as a style reference. Do not import anything from `games.lights_out` or any other game. Names differ (`min_moves`) and so do the problem texts: use exactly the words the spec lists (`invalid`, `unsolvable`, `search limit`, `min_moves`, `already solved`).

Use `games.latin_square.solver.solve` and `engine.search.SearchLimitError`. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- Index line: exactly two words, `<name> <min_moves>`. `name` only `a-z`, digits and `_` (so no capitals, no `-`, no `.`, no non-ASCII). `min_moves` only plain ASCII digits (`0-9`, no sign, no `.`, no non-ASCII digits) and at least 1.
- Duplicate names, a missing `.txt` file, and a `.txt` file in the folder that is not in the index (other than `index.txt`) are all `ValueError`.
- Level text has its trailing newlines removed. Blank lines and lines starting with `#` in the index are ignored. Levels come back in index order. The default directory is `level_data` next to `levels.py`.
- `check_levels`: one problem string per bad level, in level order, each containing the level name. Problem words: `invalid` (bad text), `unsolvable`, `search limit`, `min_moves` (solver length differs from `min_moves`), `already solved`. An already solved level gets only the `already solved` problem. An empty list means all fine.

## Files to write
- games/latin_square/levels.py

## Context files
- games/latin_square/GAME_SPEC.md
- games/latin_square/solver.py
- games/latin_square/level_data/index.txt
- games/lights_out/levels.py

## Tests that must pass
- tests/games/latin_square/rules/test_levels.py
