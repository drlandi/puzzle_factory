# Human edits to this plan (honest record)

The planner (run 6, 3 repair rounds) passed 7 of 8 validation checks. The last check, "every mutant is killed", failed because 2 of 18 mutants survived. Both are equivalent mutants (no input can show a difference), which the planner should have removed itself:

1. `rules.py`, `candidates`: removing `if state.fixed[index]: return []`. A fixed cell always holds a number, so the next line (`cells[index] != 0`) already returns `[]`.
2. `session.py`, `_place`: removing `if self._solved(): return`. A solved board is full, so `legal_moves` is empty and the move is refused anyway.

Edit made by the human side of the session: both mutants deleted from `mutants.json` (18 -> 16). After that all 16 remaining mutants are killed by the tests (checked by running each one against the reference, offline). No test, spec, reference or level was changed. Human edits: 1 (two lines removed from a list).
