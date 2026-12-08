Latin square: playable game (Session and python -m games.latin_square)

Implement the "Playing in the terminal (v1)" section of `games/latin_square/GAME_SPEC.md`:

- `games/latin_square/session.py` (class `Session`): pure, no I/O. The frame text and key table in the spec are exact; the tests compare whole frames.
- `games/latin_square/__main__.py`: the thin real-keyboard entry point, no game logic, not covered by tests. `games/lights_out/__main__.py` is the same thing for another game and is shown as a model: copy its structure (it already uses `make_key_reader`, `run` and a quiet Ctrl-C), but import from `games.latin_square`, never from `games.lights_out`, `games.sokoban` or `games.sliding_puzzle`.

Use `LatinGame`, `conflicts` and `is_won` from rules, and `Level` from levels. Pure standard library. Type hints (mypy strict), ruff clean. Details that are easy to miss:

- `Session([])` raises `ValueError`. Attributes: `level_index`, `state`, `moves`, `done`, `cursor` (0 to 15). A new level starts with `moves == 0`, an empty undo history and `cursor == 0`.
- Cursor keys: `UP`/`w`, `DOWN`/`s`, `LEFT`/`a`, `RIGHT`/`d`; no wrap, a move off the board is ignored. Cursor keys still work when the level is solved.
- Keys `1` to `4` play the move `(cursor, value)`; if it is not legal (given cell or same value already there) it is ignored and NOT counted; otherwise `moves` += 1 and the previous state is pushed on the undo history. Number keys and `u` are ignored when the level is solved.
- Mistakes are allowed: writing a duplicate is a normal counted move.
- `u` restores the previous state and subtracts 1 from `moves`; nothing to undo does nothing. `r` resets state, `moves`, history and puts `cursor` back to 0. A new level also resets all of these.
- `n` only works when solved; on the last level it sets `done` instead of changing level. `q` sets `done`. After `done`, every key is ignored. Unknown keys are ignored.
- Frame: exactly 7 lines joined by `\n`, no trailing newline: title `Latin square - level {i+1}/{count}: {name}`, 4 board lines, `Moves: {moves}  Best: {min_moves}`, the status line (an EMPTY line when there is nothing to say), then `Keys: wasd/arrows move, 1-4 write, u undo, r restart, q quit`. That makes 8 lines in total (title, 4 board, moves, status, keys).
- Board cell is exactly 3 characters, cells joined with no separator: the cursor cell is `[x]` (the cursor mark wins over conflict, no `!`); a conflict cell not under the cursor is `!x `; any other cell is ` x `. `x` is `.` for empty, else the digit.
- Status line: `Solved! Press n for the next level.` when solved and not the last level; `Solved the last level! Press n to finish.` when solved on the last level; otherwise `Conflicts: {k}` with `k = len(conflicts(state))` if non-empty; otherwise the empty string.

## Files to write
- games/latin_square/session.py
- games/latin_square/__main__.py

## Context files
- games/latin_square/GAME_SPEC.md
- games/latin_square/rules.py
- games/latin_square/levels.py
- engine/terminal.py
- games/lights_out/__main__.py

## Tests that must pass
- tests/games/latin_square/rules/test_session.py
