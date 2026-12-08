# Validation report

| check | result | detail |
|---|---|---|
| plan files and spec sections | pass |  |
| tests skip cleanly before the game exists | pass |  |
| tests are ruff clean | pass |  |
| all tests pass on the reference | pass |  |
| suite runs in under 120 s | pass | 5.7 s |
| reference accepts the level pack | pass | OK |
| at least 12 valid mutants | pass | 18 valid, 0 rejected |
| every mutant is killed by the tests | **FAIL** | rules.py: 'if state.fixed[index]:\n        return []\n    if state.cells[' -> 'if state.cells[index] != 0:\n        return []'; session.py: 'if self._solved():\n            return\n        move = (self.c' -> 'move = (self.cursor, value)' |

Test suite against the reference: 5.7 s.

Mutants killed: 16. Survived: 2. Rejected as invalid: 0.
- Survived: rules.py: 'if state.fixed[index]:\n        return []\n    if state.cells[' -> 'if state.cells[index] != 0:\n        return []'
- Survived: session.py: 'if self._solved():\n            return\n        move = (self.c' -> 'move = (self.cursor, value)'
