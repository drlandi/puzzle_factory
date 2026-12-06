# Sokoban pilot report

Date: 2026-12-05. Scope: everything from the first real builder run (issue #20) to the playable game (PR #37).
Sources: `costs.csv` on the `cost-log` branch, the PR bodies, GitHub timestamps, `metrics/builder_runs.md`, `metrics/m0-benchmark.md`.

## Result in one paragraph

The factory built a playable, tested Sokoban (rules, solver, level loader and proof check, terminal game) in six
builder runs. The builder was Gemini 3.1 Flash-Lite, the reviewer Claude Haiku 5.5, the judges were tests and specs
written and approved by the human before each run, and every PR was merged by the human. The builder code for the
whole game cost **$0.030**, the reviews of those PRs **$0.009**. Three of six runs passed on the first attempt, and
the other three passed within three. All six PRs were merged. Every defect found after the builder said "all checks
passed" was found by CI, by the cross-family reviewer, or by the human; none was found by the builder's own gate.

## What was built, by whom

| Part | Written by | Lines |
|---|---|---|
| Rules, solver, search, levels loader, session, terminal loop, `__main__` | Gemini Flash-Lite (builder) | 495 |
| Specs (`GAME_SPEC.md`, `engine/base.py`) | human + Claude (assistant) | 166 |
| Judge tests (rules, solver, search, levels, session, terminal) | human + Claude (assistant), validated against throwaway reference code and deliberate bugs | 838 |
| The 8 levels | human + Claude (assistant) | data |

## The six builder runs

| # | Issue -> PR | Attempts | Builder cost | Review cost | First-attempt pass |
|---|---|---|---|---|---|
| 1 | #20 rules -> #21 | 3 | $0.010049 | $0.002719 | no |
| 2 | #24 rules bug -> #25 | 1 | $0.003649 | $0.000729 | yes |
| 3 | #27 search -> #29 | 2 | $0.002890 | $0.000715 | no |
| 4 | #28 solver -> #30 | 1 | $0.001605 | $0.000727 | yes |
| 5 | #33 levels -> #34 | 1 | $0.002240 | $0.001489 | yes |
| 6 | #36 playable game -> #37 | 2 | $0.009126 | $0.002468 | no |
| | **Total** | 10 model calls | **$0.029559** | **$0.008847** | **3 of 6** |

- Average cost per accepted PR (builder + one review): **$0.0064**. Whole month logged (all milestones, including the M0 model benchmark): about $0.46 of the $15 budget.
- Attempt failures: 2x rule tests, 1x mypy, 1x ruff, plus the whole-repo lint gap of run 1 (below).
- Gemini ran on the free tier, so its real bill was $0. The numbers above are the virtual price we log. The Claude reviews were paid.
- Not counted: the assistant's own usage for writing specs, tests and tooling (not measured in this project).

## What caught what

| Problem | Found by | Notes |
|---|---|---|
| Builder said "all checks passed" while CI failed (import order, whole-repo lint) | CI | Builder only linted its own files. Fixed: it now runs `ruff` and `mypy` on the whole repo like CI. |
| Rules dropped interior all-space rows, 43 rule tests passed | **Reviewer** (Claude Haiku) | The judge tests were too weak. Fixed by a regression test and run 2. |
| Generic search re-expands the start state once; state count off by one | Reviewer | Answers stay correct. Not fixed. |
| Level names are not validated (path like `../x` possible) and `+3` is accepted as a number | Reviewer | Minor; only trusted repo data. Not fixed. |
| Ctrl-C shows a traceback instead of quitting (`tty.setcbreak` keeps signals on) | Reviewer | Real, untested file. Not fixed. |
| Esc followed by another key swallows that key | Reviewer | Real, low impact. Not fixed. |
| Title line not visible in the Codespace terminal | Human, playing | Not reproduced in a test terminal, cause unknown. |

Reviewer usefulness (all findings read by hand): runs 1 to 4 about 1 real finding per PR, but with many context-blind
claims ("no tests in the diff", about 7 of 8 points in run 4). After the reviewer was given the spec, the full changed
files and related tests (PR #31), the blind claims dropped to one "Unverified:" line per review, and every review of
runs 5 and 6 contained 2 real findings out of 4. Small sample: 3 reviews after the change.

## Human work

- Merged 29 PRs in total (6 from the builder, 23 from the assistant), each after a CI result and, for the builder PRs, a review comment.
- One extra click per builder PR: **Approve workflows to run**. GitHub holds back CI on PRs opened by the built-in token (tested in PR #16; the "dispatch CI" alternative does not satisfy the required check).
- One manual commit on a builder PR (the regression test for run 2).
- Clicks per builder run: label the issue, approve workflows, merge (3). Earlier runs needed extra rounds for fixes.

## Honest limits

- **Six runs, one builder model, one game.** No statistics, only a record. Nothing here shows the factory works for other games or other builders.
- **The judges were written with the same assistant family as the reviewer.** Judge tests were checked with deliberate-bug experiments (every surviving bug led to a stronger test), but an independent human review of the specs and test expectations has not happened.
- **The builder's first gate was too weak** (fixed after run 1). The "first-attempt pass" column measures that gate, not correctness.
- **The solver minimises moves, not pushes** (SPEC.md asks for pushes). Declared in `GAME_SPEC.md`, not done.
- **No second reviewer and no escalation model** were used (DeepSeek second review and Sonnet escalation are designed but not wired).
- **Gemini free tier:** real cost $0 and subject to rate limits and data-use terms not examined here.
- **Playability was checked by one human on a hosted terminal** (levels 1 to 8 reached, level 8 felt very hard), not by usability testing.

## Backlog from this pilot

1. ~~Fix Ctrl-C, Esc swallowing, level-name validation, start-state revisit~~ done, see the update below.
2. Investigate the missing title line.
3. Minimise pushes instead of moves.
4. Independent review of `GAME_SPEC.md` and the expected numbers in the tests: done once by a model of another family (DeepSeek), a human review has still not happened.
5. ~~Second game (Lights Out)~~ done, see the update below.

## Update, same evening: independent review, bug batch, second game

**Independent spec review (DeepSeek flash, issue #40).** It took three tries: the model spends hidden thinking tokens inside its output limit, and two runs came back empty ($0.064 wasted) before thinking was switched off for that provider. The third run cost $0.011 and found no code bug but four places where the tests asked for more than the spec said (character for a player on a goal, order of tied shortest paths, the base class of `SearchLimitError`, order of problems and the "already won" rule). All four were fixed in the spec; the code already behaved that way. It also pointed out, fairly, that levels 5 to 8 minimums were trusted from the solver.

**Bug batch (run 7, five builder issues, about $0.066).** Four small bugs: Esc swallowing the next key, level names not validated, search counting the start state twice, a Ctrl-C traceback. The first two attempts failed: once because the issue did not show the builder the files it had to edit (it rewrote them blind and broke ten tests), once because four fixes at once were too much. Split into two small issues, the level-name and Ctrl-C part passed on attempt 1. The key-reader fix failed six attempts over two issues on one case (`ESC [ Z` must be swallowed whole) even with the rule written out; a human finished it by deleting two lines. Detail in `metrics/builder_runs.md`.

**Second game, Lights Out (four builder issues, about $0.019).** Spec, six levels (minimums confirmed by brute force), 115 tests (checked with a throwaway reference and 26 wrong versions) were written first. Then rules, solver, levels and the playable session each went through the builder, one merge at a time. Every piece passed on attempt 1 or 2. **No change was needed to `engine/` or `factory/`, and no human code fix.** The full suite is 447 tests. The playable game was run in a simulated terminal (keys, frame, Ctrl-C).

**What this changes about the honest limits.**
- "One game" is now two, and the second needed no change to the factory. Still one builder model, and Lights Out is the easier game; the judges were written by an assistant that had just finished Sokoban, with a reference solution at hand. The honest claim is that the process transfers, not that a harder game would go as smoothly.
- The cost that matters is not the model: about $0.12 of builder calls for both games, against hours of judge writing and checking. A cheaper process needs cheaper judges, not a cheaper model.
- The cheap builder has a stubborn weak spot (the `ESC [ Z` case). A stronger fallback model is still designed and not wired.
- Two advisory failures came from the same cause, hidden thinking tokens eating the output limit (DeepSeek twice, then the Haiku reviewer on a 23K-token PR). Both now report "no text" clearly and the limits are raised. One Reviewer false alarm (it said new files were missing because it saw the state before the merge) shows the review sees a snapshot of the base branch.
- GitHub once refused the push of a builder branch for no visible reason; a re-run worked.

Month total logged: about $0.26 of the $15 warn level.
