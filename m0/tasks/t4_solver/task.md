# T4: find a shortest solution

Write the file `solver.py` containing one public function:

```python
def solve(state: State) -> str | None
```

`State` is defined in the provided `state.py`. The provided `moves.py` has `apply_move(state, move) -> State | None` and `is_won(state) -> bool` (rules as in the earlier task: `U`, `D`, `L`, `R`; `apply_move` returns `None` for an illegal move). A working `parse_level` is in `parse.py`. You may use these functions.

## Rules

- Return a string of moves (only the letters `U`, `D`, `L`, `R`) that, applied one by one with `apply_move` starting from `state`, leads to a won state (every box on a goal).
- The string must be a **shortest** solution: no other solution has fewer moves. Every move counts, whether or not it pushes a box. If several shortest solutions exist, any one is accepted.
- If `state` is already won, return the empty string `""`.
- If no sequence of moves can reach a won state, return `None`. This must happen in reasonable time: the search must stop (do not loop forever on positions you have already seen).
- Do not modify the input.
- Test levels are small (at most about 10 columns by 7 rows with up to 3 boxes). Your function must answer each one in a few seconds.
