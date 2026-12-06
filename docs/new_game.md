# Adding a new game: checklist

This is what Sokoban, Lights Out and the sliding puzzle had in common. It is the nearest thing to a "template" the factory has. Each step names who does it today, so the next game can be measured against the same list.

Legend: **human** = Landi or the assistant working with Landi; **builder** = the cheap model, through a labelled issue; **CI** = automatic.

## 0. Pick the game
- **Human.** Small rules, one empty-handed mental model, a solver that finishes fast on small boards. A game is a good fit when "is this level solvable and what is the shortest solution" can be answered by search or by algebra.
- Decide the size limits now. Sokoban and the sliding puzzle use search (state count is the limit). Lights Out used linear algebra, so board size was not limited by search.

## 1. Write `games/<name>/GAME_SPEC.md` (human)
The spec is the single source of truth: if code and spec disagree, the code is wrong. Every game spec has the same sections, in this order:
1. **Level format**: exact text, what is invalid (`ValueError`), what is ignored (trailing newline, edge blank lines).
2. **State**: one frozen dataclass, field names and types written out.
3. **Moves**: exact values, which are legal, in which order `legal_moves` lists them, what raises `IllegalMoveError` (include wrong types).
4. **Win condition**.
5. **Serialization**: `serialize` and `deserialize` round trip.
6. **Class**: the `engine.base.Game` subclass and its constructor.
7. **Solver**: the `Solution` dataclass, `solve(level_text, max_states=...)`, what it returns for unsolvable, what it lets through (`SearchLimitError`), the tie rule.
8. **Levels**: `Level(name, text, min_...)`, `load_levels`, `check_levels` with the same problem words in every game (`invalid`, `unsolvable`, `search limit`, the minimum field name, `already solved`).
9. **Session**: keys, `frame()` exact text, what is ignored.

Lesson from the first two games: the cheap builder gets one precisely specified detail wrong again and again. Write every detail that has more than one reasonable reading as an exact sentence, then give it its own test.

## 2. Write the level pack (human + search)
- Generate candidate levels by search from the solved state (breadth first), so the minimum is known without trusting the solver being tested.
- Cover a gentle start, a middle, and the hardest level the solver must handle. Put the minimum in `index.txt`.

## 3. Write the judge tests (human)
One test module per piece: `rules`, `solver`, `levels`, `session`.
- New modules start with `pytest.importorskip(...)`, so CI is green before the builder runs.
- Put an **independent oracle** in the tests (brute force, breadth first from the goal, a parity argument). It must not import the code under test.
- Cover: every invalid level class, every illegal move type, round trips, golden `frame()` text, and every `ignored` case in the spec.

## 4. Validate the judges (human)
Judges that were never run against a correct implementation prove nothing.
1. Write a throwaway **reference implementation** outside the repo and run all tests against it. Fix test mistakes (they are common: wrong expected frames, wrong indexes).
2. Run a **mutation check**: change the reference on purpose, one line at a time (swap two moves, flip a parity rule, loosen a limit, change a width). Every mutant must make a test fail. A survivor means a missing test, unless the mutant is equivalent (cannot change behaviour).
3. Keep every test fast. A full sweep over a big state space belongs in a sample, not in CI.

## 5. Judges PR (human merges)
Branch `<name>_judges`: spec, level pack, tests. CI must be green with the new tests skipped. The human merges.

## 6. Builder issues (builder)
One issue per piece, in dependency order: rules plus `__init__`, solver, levels, session plus `__main__`.
- Issue format: first-line title, `## Files to write`, `## Context files`, `## Tests that must pass`.
- The builder sees **only** the context files. List every file it must read or edit, including the spec.
- Add the label `approved` to start the run. Each PR is judged by CI; the human merges. A failed run opens a draft PR with the failure text.

## 7. Record the numbers (human)
Fill the same table as `metrics/m5_second_game.md`: judge preparation effort, builder cost, attempts per piece, human fixes, engine or factory changes forced, anything that broke. Then update `README.md` and the metrics report.

## What a future planner should automate
Steps 1 to 4 are where the human time goes. A planner model should produce the spec, level pack and judge tests from one sentence; the validation in step 4 (reference implementation plus mutants) is what makes its output trustworthy without a human reading every line.
