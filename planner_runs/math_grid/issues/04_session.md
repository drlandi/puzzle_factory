Math grid: playable game (Session and python -m games.math_grid)

Implement the "Playing in the terminal (v1)" section of `games/math_grid/GAME_SPEC.md`:

- `games/math_grid/session.py` (class `Session`): pure, no I/O. The frame text and key table in the spec are exact; the tests compare whole frames.
- `games/math_grid/__main__.py`: the thin real-keyboard entry point, no game logic, not covered by tests. `games/lights_out/__main__.py` is the same thing for another game and is shown as a model: copy its structure (it already uses `make_key_reader`, `run` and a quiet Ctrl-C), but import from `games.math_grid`, never from `games.lights_out` or `games.sokoban`.

Details that are easy to miss:

- `Session([])` raises `ValueError`. Attributes: `level_index`, `state`, `moves`, `done`, `cursor_row`, `cursor_slot`. Each level starts with `moves == 0`, empty undo history and cursor at row 0, slot 0.
- Keys: `UP`/`w` row -1 (stops at 0), `DOWN`/`s` row +1 (stops at 2), `LEFT`/`a` slot becomes 0, `RIGHT`/`d` slot becomes 1. Cursor keys still work when the level is solved.
- `+`, `-`, `*` set the operator at the cursor using the game's `apply`; `x` clears the cell back to `""` directly in the session (history holds previous states). Setting the same operator or clearing an empty cell is ignored and not counted. Each real change counts as 1 move. The cursor does not move after an edit.
- Operator edits (`+ - * x`) are ignored when the level is solved. `u` undo still works after the level is solved: it restores the previous state and subtracts 1 from `moves`; nothing to undo does nothing.
- `r` restarts: state, `moves`, history AND cursor reset. A new level resets the same things.
- `n` only works when solved; on the last level it sets `done`. `q` sets `done`. After `done`, every key is ignored. Any other key is ignored.
- Frame is exactly 8 lines joined by `\n`, no trailing newline: title `Math grid - level {i+1}/{total}: {name}`, number row, three puzzle rows, `Moves: {moves}  Best: {min_moves}`, the status line (an EMPTY line when there is nothing to say), then the keys line `Keys: w/s a/d or arrows move, + - * set, x clear, u undo, r restart, q quit`.
- Number row: each number as `{n:^5}`, joined with no separator, NOT rstripped (follow the spec; only puzzle rows are rstripped).
- Puzzle row: `{a:^5}` + op cell 1 + `{b:^5}` + op cell 2 + `{c:^5}` + `=` + `{r:^5}`, no separator, then `rstrip()`. The `=` is a bare character with no spaces added beyond the `^5` padding of neighbours. An operator cell is 5 characters: `[ + ]` (or `[ _ ]` when empty); when the cursor is on that cell it is `> + <` (or `> _ <`).
- Status: `Solved! Press n for the next level.` when solved and not the last level; `Solved the last level! Press n to finish.` when solved on the last level; otherwise empty.

Pure standard library. Type hints (mypy strict), ruff clean.

## Files to write
- games/math_grid/session.py
- games/math_grid/__main__.py

## Context files
- games/math_grid/GAME_SPEC.md
- games/math_grid/rules.py
- games/math_grid/levels.py
- engine/terminal.py
- games/lights_out/__main__.py

## Tests that must pass
- tests/games/math_grid/rules/test_session.py
