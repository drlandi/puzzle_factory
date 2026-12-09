# Game 4: Latin square, the first game planned from one sentence

Question: can a strong model (Claude Sonnet 5.5) turn one sentence into the judges (spec, tests, level pack, builder issues), checked automatically, so that the cheap builder can write the game and the human only reviews and merges? This file is the honest record. Design: `docs/planner.md`.

The sentence: "A game where you fill a 4x4 grid so every row and column has the numbers 1 to 4 once."

## Result in one paragraph

It worked, but not cleanly and not cheaply the first time. The planner needed 6 real runs. The first five failed or produced a plan that its own validation rejected. The sixth passed 7 of 8 checks, and the last check failed on two equivalent mutants, which the human side removed (one edit). After that the cheap builder wrote all four pieces at the first attempt, 148 tests pass on `main`, and no human edited any game code. The planner itself is not proven reliable: one successful plan after six runs is a sample of one.

## The six planner runs

| Run | Result | Cost | Cause and fix |
|---|---|---|---|
| 1 | failed at the 3rd call | $0.262 | Anthropic answered after the 120 s HTTP timeout. Provider `timeout_seconds` (PR #86). |
| 2 | failed at the 3rd call | $0.441 | Hidden thinking used the whole 24000-token cap, no text came back. Thinking off (PR #87). |
| 3 | failed in 19 s | $0.000 | Sonnet 5.5 rejects `thinking: disabled`; `between_tools` is the right value (PR #88). I had not checked the docs. |
| 4 | failed at the 4th call | $0.315 | The mutants step returned JSON with an escaping error. Plain-text format instead (PR #89). |
| 5 | ran to the end, validation failed | $0.509 | Tests and reference disagreed in 4 places; 1 repair round was too few, and `pytest -x` hid all but one failure. 3 rounds, all failures shown (PR #91). Draft PR #90, never merged. |
| 6 | 7 of 8 checks passed | $0.755 | 18 mutants, 16 killed. The 2 survivors were equivalent mutants (no input can show a difference). Human edit: both deleted from the list (PR #92). |

Every one of runs 1 to 4 failed in the plumbing around the model, not in the idea, and none of those faults could be found without a real run (the unit tests use a fake model). Runs 5 and 6 are the first where the planner's own logic was tested.

**Planner total: $2.28** for six runs, of which only the last was a usable plan.

## What validation caught

In run 5 the automatic checks found 4 real disagreements between the independently written tests and the reference game: the level index listed 5 of 7 level files, one level was labelled with the wrong number of empty cells (the independent oracle counted it), `count_solutions` was read differently by test and reference, and the frame had a one-character spacing difference. These would have reached the cheap builder as contradictory instructions. Run 6 had none of them.

One more finding: every run makes its own design choices. Run 5 allowed overwriting a filled cell, run 6 refused it. The "Decisions the sentence left open" list in the planner PR exists because of this, and it is the part the human must read.

## The builder phase (four issues, created from the plan)

| Piece | Builder | Attempts | Cost |
|---|---|---|---|
| rules (#93) | DeepSeek flash | 1 of 3 | $0.0075 (the first run's push to GitHub failed, so it ran twice) |
| solver (#94) | DeepSeek flash | 1 of 3 | $0.0024 |
| levels (#95) | DeepSeek flash | 1 of 3 | $0.0027 |
| session (#96) | DeepSeek flash | 1 of 3 | $0.0044 |

Builder total $0.017. Reviewer (Claude Haiku) on this game's PRs: $0.019. Game code: 410 lines (rules 132, solver 22, levels 96, session 118, entry point 42).

**The builder was not Gemini this time.** Gemini 3.1 Flash-Lite answered "503 high demand" for about an hour on every call, including five tries with waits. The builder role was switched to DeepSeek flash as a recorded exception (PR #98, with a comment in `config/roles.toml` on how to go back). So the builder numbers are not like-for-like with games 2 and 3.

## Compared with game 3

| | Sliding puzzle (game 3) | Latin square (game 4) | Reading |
|---|---|---|---|
| Who produced spec, tests, levels and issues | Claude, interactively, with the human | the planner (Sonnet 5.5), checked automatically, 1 plan edit | the judge work was automated, at a one-time cost of plumbing |
| Builder | Gemini Flash-Lite | DeepSeek flash (exception) | not comparable |
| Builder cost | $0.019 | $0.017 | about the same |
| Passed on first attempt | 3 of 4 | 4 of 4 | better, but confounded: other builder, a tiny solver (reuses the search code), more detailed issues. No claim that DeepSeek is better. |
| Human code fixes | 1 | 0 | |
| Human edits to the plan | | 1 (two lines in a list) | |
| Money spent on judges | not in the API log | $2.28 (planner) | one-time learning; later games should hit fewer failures |

## Honest limits

- One successful plan after six runs. We do not know the planner's success rate.
- The 4 builder pieces were not compared across builders. A fair comparison needs the same issues given to both.
- The human still starts the planner, reads the decisions and the spec, merges the plan, labels each issue and merges each piece. The human effort did not go to zero. It moved from writing the judges to reading them.
- From the first planner run to the last merge: about 5 hours of wall clock, including factory debugging, the pause for Anthropic credit, the Google outage and builder retries.
- Play test by the human (2026-12-09, Codespace terminal): played by hand through level 4 of 7; every next level appeared and nothing looked or felt wrong. Levels 5 to 7 were not played. Only the missing game title above the grid was noticed by me (known small gap, not covered by the tests).

## Changes to the factory made during this game (all merged)

Provider timeout option (#86), thinking off for the planner provider (#87, fixed in #88), plain-text mutants (#89), 3 repair rounds with all failures shown (#91), automatic retry on temporary server errors 429/5xx with waits of 10/30/60/120 s (#97), temporary builder swap to DeepSeek (#98).

## Next: game 5

The proof: the human writes one sentence alone, runs the planner, and only reviews and merges.
