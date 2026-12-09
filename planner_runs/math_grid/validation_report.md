# Validation report

| check | result | detail |
|---|---|---|
| plan files and spec sections | pass |  |
| tests skip cleanly before the game exists | pass |  |
| tests are ruff clean | pass |  |
| all tests pass on the reference | pass |  |
| suite runs in under 120 s | pass | 1.3 s |
| reference accepts the level pack | pass | OK |
| at least 12 valid mutants | pass | 17 valid, 1 rejected |
| every mutant is killed by the tests | pass |  |

Test suite against the reference: 1.3 s.

Mutants killed: 17. Survived: 0. Rejected as invalid: 1.
- Rejected: rules.py: 'for i in range(3):\n        op1, op2 = state.ops[i]\n        i' -> 'for i in range(3):\n        op1, op2 = state.ops[i]\n        i'
