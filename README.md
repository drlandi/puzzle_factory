# puzzle_factory

A small, honest, measurable **software factory**: cheap AI models write the code for logic-puzzle games, automatic
judges (specs, tests, solvers, CI) decide whether the code is accepted, and a human merges every pull request.
Everything is measured: cost per accepted PR, attempts, what failed and who caught it.

Two games have been built this way: **Sokoban** (the pilot) and **Lights Out** (the generalisation test).
Both are playable in a terminal, with levels whose minimum solutions are proved by a solver.

> This is a learning and measurement project, not a product. Read [Honest limits](#honest-limits) before drawing
> conclusions from the numbers.

## Play

Python 3.11 or newer, no dependencies.

    python -m games.sokoban        # push the boxes onto the goals
    python -m games.lights_out     # turn every light off

Keys are shown on screen: `wasd` or the arrow keys move, `space` presses (Lights Out), `u` undoes, `r` restarts,
`n` goes to the next solved level, `q` quits.

## How the factory works

1. **The human writes the judges first.** For each piece of a game: a precise `GAME_SPEC.md` section and tests that
   already fail (or are skipped) because the code does not exist yet. The judges are validated before use: a
   throwaway reference implementation must pass them, and deliberately wrong versions of it must be caught.
2. **The human opens an issue** that names the files to write, the context files the model may see, and the tests
   that must pass, and puts the label `approved` on it.
3. **The builder runs in GitHub Actions** (`.github/workflows/builder.yml`). A cheap model writes the files; the
   factory runs `ruff`, `mypy` and the issue's tests in a clean environment with no secrets, up to three attempts,
   feeding failures back to the model. The model never holds a GitHub token.
4. **A pull request opens.** Draft if the checks failed, ready if they passed.
5. **CI (`checks`) is the only required gate.** A second model family reviews the diff and comments, but only
   advises.
6. **The human merges.** Nothing reaches `main` without that click.

Models are chosen by role in `config/roles.toml` (prices in `config/prices.toml`): builder Gemini 3.1 Flash-Lite,
reviewer Claude Haiku 5.5, second reviewer DeepSeek flash, escalation Claude Sonnet 5.5 (designed, not wired).
A budget guard keeps the monthly API spend under a $15 warning and a $20 hard limit.

## Results so far

| | Sokoban (pilot) | Lights Out |
|---|---|---|
| Builder runs for the first playable game | 6 | 4 |
| Builder cost | $0.030 | $0.019 |
| Passed on first attempt | 3 of 6 | 1 of 4 (rest on the second) |
| Changes needed in `engine/` or `factory/` | the factory was built alongside | none |
| Human code fixes | 1 test | 0 |

Total API spend of the whole project so far, including the benchmark of three model families, the reviews and
every wasted call, is about **$0.69**. Details: [`metrics/sokoban_pilot_report.md`](metrics/sokoban_pilot_report.md),
[`metrics/builder_runs.md`](metrics/builder_runs.md), [`metrics/m5_second_game.md`](metrics/m5_second_game.md),
[`metrics/m0-benchmark.md`](metrics/m0-benchmark.md).

### What the judges caught (and what they did not)

- A builder "all checks passed" that CI then failed: the builder first only linted its own file. Now it lints and
  type-checks the whole repo.
- A real rules bug in merged Sokoban code (interior all-space rows dropped), found by the reviewer once it was shown
  the full files, fixed with a regression test.
- A cheap builder that rewrote files blind when the issue did not list them as context (ten tests broken).
- The same cheap model failing one precisely stated rule on every attempt, twice (`ESC [ Z` in the key reader, tie
  order in the Lights Out solver). The tests caught it each time; a human had to finish the fix.
- A model that returned empty reviews three times because its hidden reasoning used up the output limit; the factory
  now reports "no text" instead of posting a blank comment.

## Honest limits

- Two games, one builder model, small samples, no statistics. Lights Out is the easier game, and its judges were
  written with the experience of the first.
- **The expensive part is not the model.** Writing and validating the specs and tests costs far more effort than the
  few cents of model calls, and it is still done by a human with an assistant. A planner that turns a one-sentence
  request into validated judges is the missing piece (see the [M5 verdict](metrics/m5_second_game.md)).
- Reuse is partial: the engine (`engine/`) and factory (`factory/`) are shared, but level loading, level checks and
  the terminal session were written again for each game. A shared game template was planned and not built.
- Judges were written by the same assistant family as the reviewer. One independent review by a model of another
  family (DeepSeek) found four spec gaps and no code bugs; a human review of the specs has not happened.
- The builder's free-tier terms and rate limits were not examined.

## Layout

    engine/      shared game interface, generic shortest-path search, terminal loop
    games/       sokoban/ and lights_out/: rules, solver, levels, session, terminal entry point, GAME_SPEC.md
    factory/     builder, reviewer, model router, budget guard, cost log
    config/      roles.toml (who does what), prices.toml
    tests/       judges and tests for the engine, the factory and each game
    metrics/     run records and reports
    docs/        builder, workflows, model router, benchmark plan
    SPEC.md      the project specification, milestones and success criteria

## Development

    python -m venv .venv && source .venv/bin/activate
    pip install -e '.[dev]'
    pytest
    ruff check .
    mypy

To read the project in order: [`SPEC.md`](SPEC.md), then [`docs/builder.md`](docs/builder.md) and
[`docs/workflows.md`](docs/workflows.md), then the reports in `metrics/`.
