# T3: a game object with undo

Write the file `undo.py` containing one public class `Game`.

`State` is defined in the provided `state.py`. A working `apply_move(state, move) -> State | None` is provided in `moves.py` (it returns `None` for an illegal move and raises `ValueError` for an unknown move letter). A working `parse_level` is provided in `parse.py`.

```python
class Game:
    def __init__(self, state: State) -> None
    @property
    def state(self) -> State          # the current state
    @property
    def history_length(self) -> int   # how many moves can currently be undone
    def move(self, move: str) -> bool
    def undo(self) -> bool
```

## Rules

- A new `Game` has `state` equal to the state it was given and `history_length == 0`.
- `move(m)` applies `m` using `apply_move`. If the move is legal, it becomes the current state, the previous state is remembered, and `move` returns `True`. If the move is illegal, nothing changes (state and history stay as they were) and it returns `False`.
- An unknown move letter raises `ValueError` (the one `apply_move` raises) and changes nothing.
- `undo()` restores the state from before the most recent successful move that has not been undone, and returns `True`. If there is nothing to undo it changes nothing and returns `False`.
- Undo can be repeated: it walks back through the moves in reverse order, one per call.
- Each `Game` object has its own history. Two games never share history.
- Required property: for any legal move `m`, `move(m)` followed by `undo()` leaves `state` equal to what it was before. After any sequence of moves, undoing every successful move returns to the initial state.
