# Planner (game 4): design

Status: built (2026-12-08) and run on real input for game 4 (6 runs) and game 5 (4 runs); the run logs are below. Code: `factory/planner.py`, `factory/validate_plan.py`, `factory/cli.py plan`, prompts in `prompts/planner_*.txt`, workflow `.github/workflows/planner.yml`. The model steps are tested with a scripted fake model (`tests/factory/test_planner.py`); the validator was checked against the sliding puzzle, where it reproduced the hand result (17 deliberate breakages caught, 1 equivalent one flagged).

How to run it: Actions tab, Planner, Run workflow, type one sentence. Needs the repository secret `ANTHROPIC_API_KEY`. The workflow only works from the default branch, so it exists after this is merged.

Design changes made while building, compared with the first draft below:
- The tests step does NOT see the reference implementation, so the tests and the reference are two independent readings of the same spec. The mutants step sees the reference.
- The workflow does not create the four GitHub issues. They are saved in `planner_runs/<game>/issues/` and created by hand after the planner PR is merged (the builder needs the merged spec).
- The DeepSeek spec review is not part of the automatic run; it stays a separate workflow (`spec_review.yml`) that can be run on the planner PR.
- Generated tests are autofixed by `ruff --fix` and must pass `ruff check`, because CI lints the whole repository.
- Level file names are restricted to `[a-z0-9_]+.txt`, so a model can never write outside its game folders.
- `max_tokens_per_run` went from 200000 to 400000 and the planner role from Haiku (4096 tokens) to Sonnet (24000 tokens). Expected cost of a run: about $0.5 to $1.5, with the same monthly guard.


## Goal

Replace the hand-made part of a new game (`docs/new_game.md`, steps 1 to 4: spec, level pack, judge tests, validation) with a program that starts from **one sentence**, and measure honestly how far it gets. Games 1 to 3 showed that the human judge work is the expensive part (hours), while the builder costs about two cents.

Test sentence for game 4: *"A game where you fill a 4x4 grid so every row and column has the numbers 1 to 4 once."* (a Latin square puzzle). Game 5: Landi writes the sentence alone.

## What it is: one general program, not tied to one game

`python -m factory.cli plan --sentence "..."`, also runnable from GitHub Actions (`planner.yml`, manual "Run workflow" with a text box for the sentence). Cloud only, no local machine needed.

Fixed steps for any sentence:

1. **Scope check.** The planner may refuse: the factory only fits single-player, discrete-move, text-terminal games with a solver that finishes fast. A refusal with a reason is a valid, recorded result.
2. **Spec call.** Input: the sentence, `docs/new_game.md`, and the Lights Out `GAME_SPEC.md` as a model of the format. Output: `GAME_SPEC.md` in the same section order, plus a list of open questions it had to decide (for the human summary).
3. **Judges call(s).** Input: the new spec plus the Lights Out test files as a style model. Output: the independent oracle, `test_rules.py`, `test_solver.py`, `test_levels.py`, `test_session.py`, the level pack with minimums, and a **throwaway reference implementation**.
4. **Mutants call.** Output: a list of deliberate breakages, each `{file, old, new}`: change one line of the reference. Every `old` must occur exactly once (checked by the program).
5. **Builder issues.** Four issue texts (rules, solver, levels, session), in the proven format: files to write, context files, tests that must pass, and a list of easy-to-miss details taken from the spec.

## Automatic validation (no model, runs in CI)

`factory/validate_plan.py` does what was done by hand for game 3:

1. Copy the reference into a temporary package, run all the generated tests: **all must pass**.
2. Apply each mutant, run the tests: **each must fail** (a surviving mutant is reported; the planner gets one repair round, then the survivors go in the report).
3. Check every level: solvable, the solver's minimum equals the stated minimum, and the oracle (independent of the reference) agrees. For a puzzle with a unique answer (like Latin squares) the oracle also checks that the solution is **unique**.
4. Check speed (the whole suite under a time limit) and that ruff and mypy are clean on the reference.
5. Check the spec has every required section in the required order.

Output: `validation_report.md` (what passed, which mutants survived, cost, attempts).

## What the human sees

A pull request with: the spec, the level pack, the tests, `validation_report.md`, and the four issue texts. The PR description starts with a short plain summary: decisions the planner made that the sentence did not specify, survivors, cost. The human reads that, approves by merging, then adds the label to the first issue as in game 3.

The reference and the mutants are kept under `planner_runs/<game>/` (not part of the game, not imported), so the validation can be repeated.

## Models and cost

- Planner role changes from Claude Haiku 5.5 (4096 output tokens, never benchmarked for planning) to **Claude Sonnet 5.5**, with a high output cap (hidden thinking tokens are counted inside the cap; Haiku and DeepSeek both returned empty text that way).
- A different family reviews the result: the existing DeepSeek `second_reviewer` runs the independent spec review (`prompts/spec_review.txt`) on the generated spec, as in the Sokoban pilot.
- Expected cost: well under $1 per run. The monthly budget guard ($15 warn, $20 stop) and the per-run token cap apply through the router, as for every other call.
- The planner code is written by hand (it is factory code, not game code). That effort is recorded as part of the game 4 cost.

## What would count as success, and failure

Measured and written down for game 4, whatever the result:

| measure | how |
|---|---|
| Did validation pass (reference green, mutants all killed)? | `validation_report.md` |
| Number of planner attempts and repair rounds | cost log |
| Planner cost against about 2 hours of hand work for game 3 | cost log, session notes |
| Decisions the sentence left open, and whether the planner's choices were sensible | human read |
| Human edits needed before merging the planner PR | git diff |
| Builder first-attempt passes on the four issues | builder reports |
| Does the same program also work on a second, different sentence (game 5)? | game 5 |

Failure is a result too. Likely failure points, written down in advance so they are not excused later:

- The planner writes tests and reference from the same misreading of the spec, so the check passes while both are wrong. Validation checks consistency, not truth. The independent oracle and the human read of the decisions list are the guard.
- Weak or trivial mutants (for example mutants that change nothing). The program rejects any mutant whose `old` is not found or whose result is identical.
- Specs that are too vague for the cheap builder to follow. This shows up as builder failures and is the real end-to-end test.

## Order of work

1. This document reviewed and merged.
2. `factory/planner.py`, `factory/validate_plan.py`, prompts in `prompts/`, tests for the program itself, role config change, `planner.yml`.
3. Run on the Latin square sentence; read the summary; fix only the planner, not the output by hand, unless recorded.
4. Builder issues for the generated game; metrics file for game 4.

## Real-run log (honest record)

Each failure below was a problem in the plumbing around the planner, found only by running it for real. None was found by the unit tests, because they use a fake model.

| Run | Result | Cost | Cause and fix |
|---|---|---|---|
| 1 | failed at step 3 | about $0.26 | Anthropic answer took longer than the 120 s HTTP timeout. Provider `timeout_seconds` setting, 600 s (PR #86). |
| 2 | failed at step 3 | about $0.27 | Hidden thinking used the whole 24000-token cap, so no text came back. Thinking turned off for the planner provider (PR #87). |
| 3 | failed in 19 s | $0.00 | Sonnet 5.5 rejects `thinking: disabled` (HTTP 400); `between_tools` is the lowest setting there (PR #88). |
| 4 | failed at step 4 | about $0.32 | Steps 1 to 3 worked. The mutants step wrote JSON with an escaping mistake inside code strings. The mutants step now uses a plain-text format (`@@@ MUTANT` / `@@@ OLD` / `@@@ NEW` / `@@@ END`) that needs no escaping. Lesson: never ask a model to escape code by hand. |
| 5 | ran to the end, validation FAILED (draft PR #90, not merged) | $0.51 | First complete run (6 calls, 1 repair round). The tests and the reference disagreed in 4 places: the level index listed 5 of 7 level files, one level was labelled 9 empty cells but really has 6, `count_solutions` was read differently by test and reference, and the frame had a one-character spacing difference. One repair round was not enough, and `pytest -x` showed it only one failure at a time. Fix: up to 3 repair rounds, and the repair call now sees all failing tests at once. |

## Game 5 runs (the human's own sentence)

| Run | Result | Cost | Cause and fix |
|---|---|---|---|
| 7 | failed at the 1st call, after about 1 minute | $0.063 | The spec step returned a reply that was not one `GAME_SPEC.md` plus `decisions.md`, and not `REFUSE:`. The planner did not log what the model had said, so the cause was unknown. Fix: every step error now shows the file names the model returned and an excerpt of the reply (start and end). |
| 8 | failed at the 1st call, about 1 minute | $0.075 | Same step, same way. With the new excerpt we could see it: the model wrote a full, sensible spec (`games/arithmetic_grid/GAME_SPEC.md`) but with **no line breaks at all** (everything on one line, 16.9k characters), so the `=== FILE ===` blocks could not be read. Cause unknown: nothing in our code removes line breaks (checked). Fix: the error now also shows line-break counts and the first characters, and the spec step asks once more, with a note about line breaks. The retry is counted in the plan summary ("Format retries"). |
| 9 | failed at the 3rd call (tests) | $0.319 | Spec and reference steps worked. The tests step came back with 31,560 characters and **0 line breaks** again, so it could not be read. So this is an intermittent fault of the model's replies: 3 of 5 calls with the game 5 sentence, none in the 18 calls of runs 5 and 6 (Latin square). Fix: the one format retry now covers every file step (spec, reference, tests, mutants, issues), and the system prompt says to use normal line breaks. Retries are counted in the plan summary. |
| 10 | passed all 8 checks, 0 human edits | $0.966 | 9 calls: the 5 plan steps, 3 repair rounds, and 1 format retry (a reply with no line breaks was asked for again, then read). 17 valid mutants killed, 1 rejected as invalid. Plan merged as PR #109. |
