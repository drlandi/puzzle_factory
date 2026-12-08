# Validation report

| check | result | detail |
|---|---|---|
| plan files and spec sections | pass |  |
| tests skip cleanly before the game exists | pass |  |
| tests are ruff clean | pass |  |
| all tests pass on the reference | **FAIL** | )             if len(parts) != 2:                 raise ValueError(f"Invalid index line: {line}")             name, moves_text = parts             if not re.fullmatch(r"[a-z0-9_]+", name):                 raise ValueError(f"Invalid level name: {name}")             if name in seen:                 ra |
| suite runs in under 120 s | pass | 1.2 s |
| reference accepts the level pack | **FAIL** | Traceback (most recent call last):   File "<string>", line 2, in <module>   File "/tmp/tmpl0c58hub/after/games/latin_square/levels.py", line 52, in load_levels     raise ValueError(f"File not listed in index: {f.name}") ValueError: File not listed in index: twelve.txt |

Test suite against the reference: 1.2 s.

Mutants killed: 0. Survived: 0. Rejected as invalid: 0.
