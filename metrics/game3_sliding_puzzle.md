# Game 3: sliding puzzle, compared with games 1 and 2

Third game built with the same factory. Same question as M5: is each new game cheaper and faster because the factory is reused? This is the record, with the caveats. It also tested the new checklist in `docs/new_game.md`.

## Numbers

| | Sokoban (game 1) | Lights Out (game 2) | Sliding puzzle (game 3) | Reading |
|---|---|---|---|---|
| Builder runs for the first playable game | 6 | 4 | 4 (rules, solver, levels, session) | same shape as game 2 |
| Builder cost | $0.030 | $0.019 | $0.019 | same as game 2; the cost is already tiny |
| Passed on the first attempt | 3 of 6 | 1 of 4 | 3 of 4 | **better**: the issues now spell out the easy-to-miss details |
| Human code fixes | 1 test by hand | 0 | 1 (two details in the rules parser, 3 lines) | same kind of miss as before |
| Changes forced in `engine/` | (written for it) | 0 | 0 | reused as is |
| Changes forced in `factory/` | many | 0 | 0 | reused as is |
| Game-specific code | 408 lines | 397 lines | 368 lines | the game code is not reused; engine and factory are |
| Judge code (spec, tests, oracle) | | 115 tests | 131 tests, 720 lines, plus a spec and 9 levels | the expensive part, as before |
| Transient failures | 1 push glitch | 1 push glitch | 2 (Google 503 "too busy", Google read timeout) | both fixed by re-running; not our code |
| Wall clock for the builder phase (issue to last merge) | about 3 h 45 min with factory debugging | about 55 min | about 1 h, almost all of it waiting for clicks | not faster |
| Human clicks per builder piece | 3 | 3 | 3 | unchanged |

Builder cost per piece: rules $0.0110 (3 attempts), solver $0.0018, levels $0.0026, session $0.0039. Total $0.0193.

## What the checklist changed

- Writing `docs/new_game.md` first made the judge work follow a fixed order: spec, level pack, tests, reference implementation, mutation check, PR. Nothing was invented along the way.
- The builder issues for the solver, the levels and the session each listed the details a cheap model tends to miss (what to check first, which characters are valid, what is ignored). All three passed at the first attempt. The rules issue also listed details, but the model still missed two, so the improvement is real but not complete. One game is a small sample.
- The mutation check found a weak test of mine (the "bad index line" test passed for the wrong reason). Without that step the judges would have been weaker than they looked.

## What did not change

- The human-side judge work is still the largest cost. The spec, the level pack, 131 tests and their validation were written in chat by the assistant and cost far more than the $0.019 of model calls. The checklist makes it orderly, not smaller.
- The cheap builder still misses a precisely specified detail now and then (here: a non-ASCII digit and a blank line between rows). A targeted test catches it every time, which is the point of the judges.
- Level loading, level checking and session code are still written again for every game. The `templates/game/` idea from SPEC.md is still not built.

## Verdict for game 3

The factory generalised a third time with no change to `engine/` or `factory/`. Model cost is stable at about two cents a game. First-attempt success improved, and human code fixes stayed at one small fix. Human time did not drop. The next step stays the same: the planner experiment (game 4), where a strong model writes the spec, tests and issues from one sentence and the validation proves them automatically.
