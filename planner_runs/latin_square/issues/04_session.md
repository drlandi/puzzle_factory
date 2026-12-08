Latin square: playable game (Session and python -m games.latin_square)

Implement the "Playing in the terminal (v1)" section of `games/latin_square/GAME_SPEC.md`:

- `games/latin_square/session.py` (class `Session`): pure, no I/O. The frame text and key table in the spec are exact; the tests compare whole frames.
- `games/latin_square/__main__.py`: the thin real-keyboard entry point, no game logic, not covered by tests. `games/lights_out/__main__.py` is the same thing for another game and is shown as a model: copy its structure (it already uses `make_key_reader`, `run` and a quiet Ctrl-C), but import from `games.latin_square`, never from `games.lights_out` or any other game.

Details that are easy to miss:

- Attributes: `level_index`, `state`, `moves`, `done`, `cursor` (cell index 0..15, starts at 0 on every level). `Session([])` raises `ValueError`.
- Cursor keys: `w`/`UP` up, `s`/`DOWN` down, `a`/`LEFT` left, `d`/`RIGHT` right; a move off the board edge is ignored (no wrapping, the cursor does not jump to the next row).
- `1`-`4` write that value with the move `(cursor, value)`. An illegal move (fixed cell, filled cell, repeated in row or column) is ignored and NOT counted and not put in the undo history. A legal one: `moves += 1` and the previous state is pushed on the history.
- Number keys are ignored when the level is solved. Cursor keys, `u` and `r` still work when solved.
- `u` restores the previous state and subtracts 1 from `moves`; nothing to undo does nothing; the cursor does not move on undo. `r` resets state, `moves`, `cursor` and history. A new level resets the same things.
- `n` only works when solved; on the last level it sets `done` instead. `q` sets `done`. After `done`, every key is ignored. Any other key is ignored.
- Frame: exactly 8 lines joined by `\n`, no trailing newline: title `Latin square - level {i+1}/{count}: {name}`, 4 board rows, `Moves: {moves}  Best: {min_moves}` (two spaces before `Best`), the status line (an EMPTY line when there is nothing to say), then `Keys: wasd/arrows move, 1-4 fill, u undo, r restart, q quit`.
- Each cell is 3 characters: `[x]` for the cursor cell, ` x ` otherwise, where `x` is the digit or `.` for empty. The 4 cells are joined with no separator (12 characters per row, no trimming). Clue cells look the same as player cells.
- Status line priority: `Solved! Press n for the next level.` (solved, not last level); `Solved the last level! Press n to finish.` (solved, last level); `Stuck: no legal move. Press u to undo.` (not solved and `legal_moves` empty); otherwise empty.

Pure standard library. Type hints (mypy strict), ruff clean.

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
