# Puzzle Factory — Project Specification (v0.2, draft)

Status: draft for review. Owner: Landi. Date: 2026-11-10.
Changes in v0.2: separates the reusable factory from the games it produces; adds a second-game generalization milestone (M5), reuse metrics and a per-game template.

## 1. Purpose

Build a small, honest, measurable "software factory": a pipeline in which AI agents implement puzzle-game features from human-approved GitHub issues, and automated checks decide whether the result is acceptable. The factory's first product is a set of logic-puzzle games (starting with Sokoban).

The project exists to answer one question with data, not marketing: **how much useful, correct software can a cheap, mostly-cloud-API factory produce per dollar and per hour of human attention?**

The games are the test bed. The measurements are the deliverable.

### 1.1 Factory versus games

Two things are being built and they must not be confused:

- **The factory** is the reusable machine: issue workflow, builder and reviewer agents, CI gates, protected paths, the oracle pattern, cost log and metrics.
- **The games** are what the factory produces. Sokoban is the **pilot** that proves the loop works on one game. It is not the goal.

The real goal is a factory that can produce **several different puzzle games**. Success is therefore judged on whether the second game is cheaper and faster than the first because the factory is reused (see M5 and section 10). If game 2 costs as much as game 1, we built a Sokoban generator, not a factory.

### 1.2 Scope of "different games"

The factory targets games whose rules can be verified by code (a deterministic rule set and a checkable win condition). Examples: Sokoban, Lights Out, Minesweeper, 15-puzzle, sudoku, nonograms, simple text puzzles. It does **not** claim to support action games, open-ended text adventures or anything whose quality cannot be checked by an oracle. Each new game still needs its own rules spec, rule tests and solver; the agents write the implementation, the human approves the rules.

## 2. Non-goals

- No fully autonomous merging in v0.1. A human merges every PR.
- No "generate a fun game from nothing". Game design, taste and difficulty tuning stay human.
- No promise of "any game". Only games with machine-verifiable rules are in scope (section 1.2).
- No graphics, audio or asset generation. Terminal front end only until the factory has proven itself.
- No self-improvement loops that invent their own work. Agents act only on issues a human has approved (Ona's idle agents generated churn that inflates PR counts; we avoid that).
- No local-model builder. The development laptop (about 7.4 GB RAM, no GPU) can only run small models. Local models may be used later for cheap auxiliary tasks.
- No claims beyond what the logs support.

## 3. Constraints

| Item | Decision |
|---|---|
| Core language | Python 3.12+ |
| Tooling | pytest, hypothesis (property tests), ruff, mypy (strict on the core) |
| Factory runtime | GitHub Actions (hosted runners) |
| Source of truth for tasks | GitHub issues and PRs (no state files in the repo) |
| Budget | **Target $15/month, hard stop $20/month** for all model API usage |
| Human merge policy | Human reviews and merges every PR (v0.1) |
| Repository | Public, to make the results checkable |

Python implication: a later browser version would need Pyodide or a rewrite of the front end. This is accepted; the core stays UI-free so the cost of that later decision is contained.

## 4. Architecture (the product)

Strict separation of logic and presentation, so the logic can be verified without looking at a screen.

The repository separates what is shared by all games from what is specific to one game.

```
puzzle_factory/
  engine/              SHARED across games
    base.py            abstract Game interface: initial state, legal moves,
                       apply move, is_won, serialize/deserialize
    search.py          generic BFS/A* over any Game (basis of each solver)
    terminal.py        generic stdin/stdout loop and renderer interface
    replay.py          keystroke replay + golden-frame test helpers
  games/
    sokoban/           GAME-SPECIFIC (pilot)
      GAME_SPEC.md     rules, win condition, level format, acceptance criteria
      rules.py         implements the Game interface
      solver.py        uses engine/search.py with a game heuristic
      render.py        game-specific drawing
      levels/          hand-picked and generated levels
    <next_game>/       same layout, created from the template
  generators/          level generation, always validated by the solver
  tests/
    engine/            tests for shared code
    games/<game>/
      rules/           human-written or human-approved rule tests
      property/        hypothesis tests (e.g. undo(move(s)) == s)
      golden/          recorded input replays with expected frames
  templates/game/      scaffold copied when starting a new game
```

Rules:
- `engine/` and `games/*/rules.py` must not do I/O; only the terminal layer reads or writes.
- All randomness takes an explicit seed.
- A level is "shipped" only if the solver proves it solvable and reports its minimum solution length (pushes for Sokoban, moves for others).
- A new game is started from `templates/game/` plus a human-approved `GAME_SPEC.md`. Agents do not invent rules.
- The `Game` interface in `engine/base.py` is a protected path; changing it requires human approval because every game depends on it.

Honest caveat: with one game, the right shape of `engine/` is not yet known. In M1 to M4 the shared interface is **extracted from Sokoban**, then stress-tested by game 2 in M5. Expect it to change; that is the point of the milestone.

## 5. Factory design (the process)

Roles, kept deliberately small:

1. **Human (Landi)** — writes specs and acceptance criteria, approves issues, writes or approves rule tests, merges PRs.
2. **Planner (assisted)** — turns an approved feature into small single-concern issues with acceptance criteria. Output is reviewed by the human before the issues are labeled `approved`.
3. **Builder agent** — triggered by the `approved` label on an issue. Opens a PR. Cheap model.
4. **Reviewer agent** — triggered on PR open. Must be a **different model family** from the builder. Posts a structured review; cannot merge.
5. **CI** — ruff, mypy, pytest (rules, property, golden), solver validation of any level touched. Required to pass before a human may merge.

Protected paths (CODEOWNERS, human approval required, agents may not modify): `.github/`, `SPEC.md`, `tests/rules/`, `core/solver/` oracle contract tests, and the cost-accounting scripts. This prevents the builder from passing CI by editing the judges.

Agents act under a **dedicated bot account**, never under the owner's identity, so autonomy and attribution can be measured honestly (Ona's agents acted under the host's identity, which blurs the audit trail).

## 6. Cost and safety rules

- Every model call is logged to `metrics/costs.csv`: timestamp, issue/PR number, role, model, input tokens, output tokens, computed cost.
- Per-run token cap on every agent job; jobs abort when exceeded.
- Monthly guard: a scheduled job sums the month's costs; at **$15** it labels the repo `budget-warning` and stops new builder runs; at **$20** all agent workflows are disabled.
- API keys live only in GitHub Secrets. Agents run with minimal repository permissions (no admin, no workflow edits, no secrets exfiltration paths).
- Agents get no access to production systems or personal data. There is none in this project by design.
- Model selection is decided in Milestone 0 after checking current prices; no model or price assumptions are baked into this spec.

## 7. Metrics (defined before any data exists)

Recorded per issue/PR in `metrics/`, summarized weekly. Definitions are fixed here so they cannot drift to flatter the result.

| Metric | Definition |
|---|---|
| Cost per merged PR | Sum of all logged model costs attributable to the PR, including failed and retried runs |
| Cost per accepted feature | Same, summed over all PRs of an approved feature |
| Time to close | Issue `approved` label to PR merge; report **median, mean and p90** |
| First-attempt CI pass rate | Share of PRs whose first CI run passes (no retries counted) |
| Human intervention | Any human commit, any human edit to a PR branch, any human comment that instructs the agent to change course, any manual re-trigger. Merge approval alone is **not** counted, because every PR gets one in v0.1 |
| Autonomy rate | PRs merged with zero human intervention / PRs merged |
| Escaped defects | Bugs found after merge to `main`, labeled `escaped`, with who found it (human, test, user) |
| PR size | Lines changed per PR; report distribution, not only the total |
| Rework | Number of agent iterations per PR, and PRs closed without merge |
| Human attention | Minutes the human spends per PR (self-reported in a field on the PR) |
| Reuse ratio (per game) | Lines in `engine/` and `templates/` used unchanged by the game / lines the game needed in total; plus the number of `engine/` changes the game forced |
| Game-over-game cost | Total cost, human minutes and elapsed time to reach "playable with validated levels" for game N, compared with game 1 |

Idle or self-initiated agent work is forbidden, so every PR traces to a human-approved issue.

## 8. Test strategy

- **Rule tests**: human-written or human-approved, express the actual game rules (push one box, cannot push two, cannot push into a wall, win condition).
- **Property tests**: invertibility of undo, move determinism, no state with a box lost or duplicated.
- **Oracle tests**: the solver is the independent judge. For every shipped level the solver must find a solution, and replaying it through the game core must reach a win.
- **Golden replays**: recorded keystroke sequences with expected rendered frames, for the terminal front end.
- **Known limit**: tests cannot tell whether a level is *fun*, only whether it is *valid*. Fun is judged by the human.
- Planned later: mutation testing on `core/` to check that the tests are able to fail.

## 9. Milestones

- **M0 — Foundation (human-heavy).** Repo, CI, protected paths, cost logging, budget guard, bot account, model selection with current prices, rule tests for Sokoban written by the human. Exit: a trivial "hello" issue completes the full loop and its cost is logged.
- **M1 — Sokoban core.** Builder implements state, moves, win check, level parser from approved issues. Exit: all rule and property tests pass; metrics recorded.
- **M2 — Solver and oracle.** BFS/A* solver, solution replay validation. Exit: oracle tests green on a hand-picked level set.
- **M3 — Terminal UI.** Playable game in a terminal with golden replay tests. Exit: the human can play five levels.
- **M4 — Generator.** Level generator validated by the solver. Exit: N generated levels, all proven solvable, with difficulty reported by minimum pushes.
- **M5 — Second game (generalization test).** Choose a puzzle with different mechanics from Sokoban (candidate: Lights Out; alternatives: Minesweeper, 15-puzzle). The human writes its `GAME_SPEC.md` and rule tests; the factory builds it from `templates/game/` using the shared `engine/`. Record the reuse ratio, game-over-game cost, which `engine/` changes were forced, and where the factory broke. Exit: game 2 is playable with validated levels, or the failure is documented with data.
- **M6 — Retrospective.** Written report: all metrics, cost versus budget, what failed, what the human had to do, and whether the factory generalized. Negative results are reported with the same prominence as positive ones.

## 10. Success criteria

The project succeeds if, at M6:
1. A playable Sokoban with validated levels exists, **and**
2. A second game with different mechanics is playable with validated levels, **and**
3. The cost-per-PR and human-attention numbers are complete and honest, **and**
4. Game 2 needed measurably less cost, human time or elapsed time than game 1 (or the report explains with data why it did not), **and**
5. Monthly spend stayed under the hard stop, **and**
6. The retrospective states clearly whether the factory beat plain "human plus one AI assistant" on cost and time (estimated by the human on a comparable feature).

Failure with good data counts as a valid outcome.

## 11. Known risks

- Agents edit tests or CI to pass (mitigated by protected paths).
- Reviewer and builder share blind spots (mitigated by different model families, and by the solver oracle being non-LLM).
- Costs creep through retries (mitigated by per-run caps and the monthly guard).
- Spec ambiguity causes wrong features (mitigated by acceptance criteria on every issue and human approval before the `approved` label).
- Cheap models may fail on harder tasks; we record this rather than hide it.
- Over-fitting to Sokoban: the shared `engine/` may encode Sokoban assumptions (grid, pushes) that break for other games. M5 exists to expose this; budget for refactoring in M5.
- Budget: M5 adds a second game, so the $15/$20 monthly cap may need the work spread across more than one month.

## 12. Open questions (to resolve in M0)

1. Project name and public/private visibility.
2. Which builder and reviewer models, based on current pricing and a small benchmark on M0 tasks.
3. Whether the planner role is a separate automation or a human-assisted chat session in v0.1.
4. Which GitHub Actions free-tier limits apply, and whether runs need a different runner.
