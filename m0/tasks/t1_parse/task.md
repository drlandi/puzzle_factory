# T1: parse a Sokoban level

Write the file `parse.py` containing one public function:

```python
def parse_level(text: str) -> State
```

`State` and `LevelError` are defined in the provided `state.py` (import them with `from state import ...`).

## Level format

A level is text. Each character is one cell:

| char | meaning |
|---|---|
| `#` | wall |
| space | floor |
| `.` | goal |
| `$` | box |
| `*` | box standing on a goal |
| `@` | player |
| `+` | player standing on a goal |

Coordinates are `(row, col)`. Row 0 is the first row kept after blank-line trimming, column 0 is the first character of a line (leading spaces count).

## Rules

1. Split the text at `"\n"`. Remove lines that are empty or contain only spaces from the **start** and from the **end** of the list. Blank lines in the **middle** stay and are rows of floor. If no lines remain, raise `LevelError("empty")`.
2. Any character outside the seven in the table (letters, digits, tabs, `"\r"`, ...) raises `LevelError("bad_char")`.
3. Count players (`@` and `+`). Zero players raises `LevelError("no_player")`. More than one raises `LevelError("multiple_players")`.
4. Count boxes (`$` and `*`) and goals (`.`, `*` and `+`). If the counts differ, raise `LevelError("box_goal_mismatch")`.
5. If several problems exist, report the first one in the order of rules 1, 2, 3, 4.
6. On success return a `State`:
   - `height` is the number of rows, `width` is the length of the longest row (every character counts, including trailing spaces). Shorter rows count as padded with floor on the right.
   - `walls`, `goals`, `boxes` are frozensets of `(row, col)`; `player` is one `(row, col)`.
   - A `*` is both a box and a goal. A `+` is both the player and a goal.
   - Floor cells are not stored.
