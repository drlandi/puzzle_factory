# M0 builder benchmark runner

Implements section 4 of `M0_BENCHMARK_PLAN.md` (builder protocol). The reviewer protocol (seeded-bug test) is a later PR.

## What one run does

1. The runner builds a prompt from the task text (`m0/tasks/<task>/task.md`), the provided files and the **visible** tests.
2. It calls the chosen role through the router (budget guard and cost log always apply) and extracts the first fenced python block.
3. It runs the visible tests. If they fail it retries, up to 3 attempts, showing the model its previous code and the visible-test output (never the hidden tests).
4. After the last attempt it runs the **hidden** tests once, plus ruff and mypy --strict on the file.
5. It appends one row to `m0_runs.csv` and prints a table with **cost per accepted solution** (total cost / runs that pass the hidden tests).

On GitHub, run it from Actions -> "M0 builder benchmark" -> Run workflow (branch `main`). Results land on the `cost-log` branch next to `costs.csv`.

## Tasks

| Task | Builder writes | Provided to the builder |
|---|---|---|
| T1 parse | `parse.py` (`parse_level`) | `state.py` |
| T2 move | `moves.py` (`apply_move`, `is_won`) | `state.py`, `parse.py` (reference) |
| T3 undo | `undo.py` (`Game`) | `state.py`, `parse.py`, `moves.py` (references) |
| T4 solver | `solver.py` (`solve`: a shortest solution, `""` if already won, `None` if unsolvable) | `state.py`, `parse.py`, `moves.py` (references) |
| T5 deadlock | `deadlock.py` (`dead_squares`, `is_deadlocked`) | `state.py`, `parse.py` |

T1 to T3 are the easy tier: the first real run (DeepSeek flash, 2026-11-29) passed all three on the first attempt, so they cannot tell models apart (a ceiling effect). T4 and T5 are the harder tier, added so that candidates can be separated: T4 needs a correct breadth-first search with the right notion of state; T5 needs a precise reading of a geometric definition (which cells a box can never leave).

Each task has `task.md`, `test_visible.py` and `test_hidden.py` under `m0/tasks/<task>/`. Reference solutions live in `m0/reference/` and are tested against both test files.

## Money limits (three layers)

- `--max-usd` (workflow input, default 1.00): stops the benchmark when all logged calls whose ref starts with `m0-` add up to this amount. The M0 plan's total cap is $3.
- The router's monthly guard ($15 warn, $20 stop) and the per-run token cap in `config/m0.toml`.
- The provider's own balance: DeepSeek simply stops when the prepaid balance is zero.

The cap is checked **before each run**, so one run can overshoot it by at most one run's cost (a few cents at DeepSeek prices).

## How we know the hidden tests are worth anything

`tests/m0/test_tasks.py` takes each reference solution, applies 31 realistic mistakes (push two boxes, swapped row/column, undo that does not pop, history shared between games, a solver that remembers only the player's position, depth-first search that returns a longer solution, ignoring where the player must stand, ...) and requires the hidden tests to fail on every one. Writing this test found a real gap (a swapped row/column for the player went unnoticed) which is now covered.

## Known limitations (honest list)

1. **The hidden tests were drafted by Claude, not by the human owner.** The M0 plan says human-written. They have not been reviewed by a human yet. Until they are, treat M0 results as provisional.
2. **The hidden tests are in a public repository.** A future model could have seen them in training. Acceptable for a first benchmark; noted.
3. **Model-written code is executed.** It runs on a throw-away GitHub runner with a 60 s timeout and an environment without API keys or tokens (tested). It is **not** network- or filesystem-isolated.
4. **Only DeepSeek is configured.** Other candidates need an account, a secret, a price entry and a role in `config/m0.toml`.
5. **Thinking mode:** deepseek-flash reasons by default and bills hidden reasoning tokens as output. The output cap is 8192 tokens. If the logged tokens disagree with DeepSeek's Usage page, fix the adapter before trusting cost numbers.
6. **Tiny samples:** 3 tasks x a few runs is a smoke-level benchmark, not statistics. Report spreads, not just averages.
7. **The 70 percent threshold** is applied to run-level hidden-test success (all hidden tests of a task must pass for the run to count as accepted).


## Candidates (added 2026-11-29)

| Role | Model | Price (per Mtok in/out) | Notes |
|---|---|---|---|
| builder_deepseek | deepseek-flash | 0.30 / 1.20 | peak, cache-miss price (overestimate) |
| builder_haiku | claude-haiku-5-5 | 0.10 / 0.50 | prompts over 100K tokens cost 5x; ours are far below |
| builder_gemini_lite | gemini-3.1-flash-lite | 0.25 / 1.50 | free tier charges $0 really; we log the paid price as a virtual cost |

A run builds only the provider of the role it was asked for, so it needs only that provider's key.
Prices for Haiku and Gemini were taken from third-party pages and search snippets, not read on the
official pages by a human: compare them before trusting the cost numbers. Google changes several
Gemini prices on 2026-12-01. Gemini free-tier prompts may be used by Google to improve products.
First contact with a new provider: run the "Smoke test" workflow with role `smoke_anthropic` or
`smoke_gemini` before any benchmark run.

## Lint reasons (added 2026-11-29)

When `ruff` or `mypy --strict` fails on a solution, the `note` column of `m0_runs.csv` now holds the
rule codes and how often each fired (for example `ruff: E501x3`). Only codes are recorded, never code.

## DeepSeek output cap finding (2026-11-29)

With `max_output_tokens = 8192`, 5 of 7 DeepSeek T4 runs ended in "no code block": every call used exactly
8192 output tokens (hidden thinking included) before writing code. The two T4 runs that did produce code
passed all hidden tests. Role `builder_deepseek_32k` (same model, 32000 cap) tests whether the cap, not the
model, caused the failures. The per-run token cap was raised to 250000 so 3 attempts fit.

## Reviewer benchmark (added 2026-11-29)

`python -m m0.review` (workflow "M0 reviewer benchmark") gives a candidate reviewer eight pull-request
diffs: six with one realistic bug each, two clean with a harmless rewrite. The reviewer sees the task
statement, the unchanged given files and the diff, never the tests, and uses the factory's own review
prompt. Scoring is automatic: a bug is *flagged* if the verdict is REQUEST CHANGES and *located* if the
reply also names the function that holds the bug (strict detection, used for the pass rule). A clean diff
that is flagged is a false alarm. Pass rule: strict detection of at least 5 of 6 and at most 1 false alarm.
Results go to `m0_reviews.csv` on the `cost-log` branch. `tests/m0/test_review.py` proves that every bug
fails the hidden builder tests and every clean case passes them.
Limits: only one pass of eight cases per run; location words are a simple keyword match; the bugs are
mutations of reference solutions, not bugs a model made.
