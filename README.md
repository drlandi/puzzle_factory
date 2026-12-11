# puzzle_factory

A small, honest, measurable **software factory**: cheap AI models write the code for logic-puzzle games, automatic
judges (specs, tests, solvers, CI) decide whether the code is accepted, and a human merges every pull request.
Everything is measured: cost per accepted PR, attempts, what failed and who caught it.

Five games have been built this way: **Sokoban** (the pilot), **Lights Out**, a **sliding puzzle**, a **Latin square**
and a **math grid**. All are playable in a terminal. For the last two, a strong model (the "planner") wrote the specs,
tests and level packs from the human's own words, and automatic validation checked them.

> This is a learning and measurement project, not a product. The games are puzzles and are not meant to be fun; the
> point is the factory. Read [Honest limits](#honest-limits) before drawing conclusions from the numbers.

## Play

Python 3.11 or newer, no dependencies.

    python -m games.sokoban         # push the boxes onto the goals
    python -m games.lights_out      # turn every light off
    python -m games.sliding_puzzle  # slide the tiles into order
    python -m games.latin_square    # fill the grid, each number once per row and column
    python -m games.math_grid       # choose + - * so each row gives its result

Keys are shown on screen: `wasd` or the arrow keys move, `space` presses (Lights Out), `u` undoes, `r` restarts,
`n` goes to the next solved level, `q` quits. In the math grid, `+`, `-` and `*` set an operator and `x` clears it.

## How the factory works

1. **The judges come first.** For each piece of a game there is a precise `GAME_SPEC.md` section and tests that
   already fail (or are skipped) because the code does not exist yet. For games 1 to 3 a human wrote them with an
   assistant. From game 4 on, the **planner** (Claude Sonnet 5.5) turns an idea into spec, reference game, tests,
   level pack, deliberately wrong versions ("mutants") and four builder issues, and a program (no model) validates
   the plan: the reference must pass the tests, and every mutant must be caught. The human reads the list of
   decisions the idea left open. See [`docs/planner.md`](docs/planner.md).
2. **The human puts the label `approved` on an issue** that names the files to write, the context files the model
   may see, and the tests that must pass. That label is the permission to start spending money.
3. **The builder runs in GitHub Actions** (`.github/workflows/builder.yml`). A cheap model writes the files; the
   factory runs `ruff`, `mypy` and the issue's tests in a clean environment with no secrets, up to three attempts,
   feeding failures back to the model. The model never holds a GitHub token. If the builder's provider stays
   unavailable after its retries (a temporary server error), a second model answers that attempt and the pull
   request says so.
4. **A pull request opens.** Draft if the checks failed, ready if they passed.
5. **CI (`checks`) is the only required gate.** A second model family reviews the diff and comments, but only
   advises.
6. **The human merges.** Nothing reaches `main` without that click.

Models are chosen by role in `config/roles.toml` (prices in `config/prices.toml`): planner Claude Sonnet 5.5,
builder DeepSeek flash (Gemini 3.1 Flash-Lite until 2026-12-09, now the fallback), reviewer Claude Haiku 5.5, second
reviewer DeepSeek flash, escalation Claude Sonnet 5.5 (designed, not wired). A budget guard keeps the monthly API
spend under a $15 warning and a $20 hard limit.

## Results so far

| | Judges made by | Builder | Builder cost | Passed on first attempt | Human code fixes |
|---|---|---|---|---|---|
| Sokoban (pilot) | human + assistant | Gemini | $0.030 | 3 of 6 runs | 1 test |
| Lights Out | human + assistant | Gemini | $0.019 | 1 of 4 | 0 |
| Sliding puzzle | human + assistant | Gemini | $0.019 | 3 of 4 | 1 (3 lines) |
| Latin square | planner, 6 runs, $2.28 | DeepSeek flash | $0.017 | 4 of 4 | 0 (1 edit to the plan) |
| Math grid | planner, 4 runs, $1.42 | Gemini failed 3 runs, then DeepSeek flash | $0.079 | 3 of 4 pieces | 0 (0 edits to the plan) |

The factory code in `engine/` and `factory/` was reused for games 2 to 5; changes to it came from failures
(retries, the fallback builder, planner repairs), not from the games themselves.

Total API spend recorded by the factory's own cost log, up to 2026-12-09: about **$4.64**, of which **$3.71** is
planner calls. That includes the benchmark of three model families, every review and every wasted call. Details:
[`metrics/sokoban_pilot_report.md`](metrics/sokoban_pilot_report.md),
[`metrics/builder_runs.md`](metrics/builder_runs.md), [`metrics/m5_second_game.md`](metrics/m5_second_game.md),
[`metrics/game3_sliding_puzzle.md`](metrics/game3_sliding_puzzle.md),
[`metrics/game4_latin_square_planner.md`](metrics/game4_latin_square_planner.md),
[`metrics/game5_math_grid_planner.md`](metrics/game5_math_grid_planner.md),
[`metrics/m0-benchmark.md`](metrics/m0-benchmark.md).

### What the judges caught (and what they did not)

- A builder "all checks passed" that CI then failed: the builder first only linted its own file. Now it lints and
  type-checks the whole repo.
- A real rules bug in merged Sokoban code (interior all-space rows dropped), found by the reviewer once it was shown
  the full files, fixed with a regression test.
- A cheap builder that rewrote files blind when the issue did not list them as context (ten tests broken).
- The same cheap model failing one precisely stated rule on every attempt, several times: `ESC [ Z` in the key
  reader and tie order in the Lights Out solver (a human had to finish the fix), and a non-ASCII digit and a blank
  line in the level parser of the sliding puzzle. In game 5, Gemini Flash-Lite failed the level parser of the math
  grid in three runs in a row (nine attempts): it accepted a tab, a blank line and a non-ASCII digit. The tests
  blocked it every time, nothing broken was merged, and the builder was switched.
- The planner's own validation caught four disagreements between independently written tests and the reference game
  in game 4, before they could reach the builder as contradictory instructions.
- A model that returned empty reviews three times because its hidden reasoning used up the output limit; the factory
  now reports "no text" instead of posting a blank comment.
- What the judges did **not** do: the reviewer (Claude Haiku) answered "request changes" on three of the four math
  grid builder PRs, and all three were false alarms. It had not been shown the spec. The tests and CI protected the
  code, not the reviewer.

## Honest limits

- Five games, two builder models, small samples, no statistics. The Gemini-versus-DeepSeek result is not a
  controlled comparison: the failing piece was one piece, and DeepSeek also needed three attempts on it.
- **The planner is not proven.** Two games is a sample of two. It needed 6 runs for game 4 and 4 runs for game 5,
  almost all failures in the plumbing around the model (reply format, timeouts, escaping), not in the idea. The model
  sometimes returns whole replies with no line breaks; a retry hides it and the cause is unknown. Human effort moved
  from writing the judges to reading the planner's decisions, and the idea of game 5 was vague, so those decisions
  were the model's, not the human's.
- Reuse is partial: the engine (`engine/`) and factory (`factory/`) are shared, but level loading, level checks and
  the terminal session were written again for each game. A shared game template was planned and not built.
- Judges are written by one model family (Claude) and reviewed by the same family. One independent review by a model
  of another family (DeepSeek) found four spec gaps and no code bugs; a human review of the specs has not happened.
- The automatic fallback builder has been tested only with fake providers, not in a real outage.
- Fun was not measured. The human who played the games said they are not really fun. The goal was the factory.
- The builder's free-tier terms and rate limits were not examined.

## Layout

    engine/        shared game interface, generic shortest-path search, terminal loop
    games/         sokoban/, lights_out/, sliding_puzzle/, latin_square/, math_grid/: rules, solver, levels,
                   session, terminal entry point, GAME_SPEC.md
    factory/       builder, planner, reviewer, model router, budget guard, cost log
    config/        roles.toml (who does what), prices.toml
    tests/         judges and tests for the engine, the factory and each game
    planner_runs/  the plans the planner produced (decisions, reference game, mutants, issues)
    metrics/       run records and reports
    docs/          builder, planner, workflows, model router, benchmark plan, new-game checklist
    SPEC.md        the project specification, milestones and success criteria

## Development

    python -m venv .venv && source .venv/bin/activate
    pip install -e '.[dev]'
    pytest
    ruff check .
    mypy

To read the project in order: [`SPEC.md`](SPEC.md), then [`docs/builder.md`](docs/builder.md),
[`docs/workflows.md`](docs/workflows.md) and [`docs/planner.md`](docs/planner.md), then the reports in `metrics/`.
