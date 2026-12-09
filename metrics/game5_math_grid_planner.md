# Game 5: math grid, planned from the human's own words

Question: can the planner turn the human's own idea, written alone and not as a tidy sentence, into a plan that passes automatic validation, and can the cheap builder then write the game? This file is the honest record. Design: `docs/planner.md`. Previous experiment: `metrics/game4_latin_square_planner.md`.

## The input was not one sentence

The human wrote several loose sentences, typos included, and said afterwards that he had no clear picture of what he wanted. The text, as given to the planner:

> i want text based math game with 4 x 4 cells , that are big and easier to look and play..... The first line will contain number from 1 to 4 in random order. Each row will be a math expressin to solve and get the resulst in row 4..... Like 1 [2] [4] -2........ So the math expression has to be 1 * 2 - 4 = -2.... The player has to figure this out... Only intergers so no division of any kind...

This is a harder and more honest test than game 4's single clean sentence. It is not a test of "one sentence".

## Result in one paragraph

The planner passed validation with no human edit to the plan, after four runs (the first three failed on the model's reply format, not on the idea). The cheap builder then wrote the four pieces, but the first builder (Gemini Flash-Lite) failed the rules piece three runs in a row. After switching the builder to DeepSeek flash, all four pieces passed and are merged: 551 lines of game code, 162 tests passing in `tests/games/math_grid`. The human played through to the last of the 6 levels: it worked, and he said it was fun but not really fun, and that he did not understand everything we did.

## The four planner runs

| Run | Result | Cost | Cause and fix |
|---|---|---|---|
| 7 | failed at the 1st call | $0.063 | Reply could not be read; the planner did not log what the model had said. Fix: errors now show file names and an excerpt (PR #106). |
| 8 | failed at the 1st call | $0.075 | The model wrote a sensible spec with no line breaks at all, so the file blocks could not be read. Cause unknown. Fix: retry of the spec step (PR #107). |
| 9 | failed at the 3rd call | $0.320 | Same fault on the tests step. 3 of 5 calls with this input, none in 18 calls for game 4. Fix: one format retry for every file step, plus a line in the system prompt (PR #108). |
| 10 | passed, 0 human edits | $0.966 | 9 calls, 3 repair rounds, 1 format retry. 17 valid mutants killed, 1 rejected as invalid. Plan merged as PR #109. |

**Planner total for game 5: $1.42** (cost log). Game 4 plus game 5 planner runs together: about $3.70. The cause of the missing line breaks is still unknown; the retry hides it, it does not explain it.

## Decisions the input left open (made by the planner, not the human)

The human's text was vague, so Sonnet 5.5 decided several things, all listed in `planner_runs/math_grid/decisions.md`. The main ones: the player is given three numbers and the result and must supply the two operators (the sentence's example `1 [2] [4] -2` could also have been read the other way); only `+ - *` with normal precedence; any move overwrites a cell; mistakes are allowed; the three rows are independent, so the minimum is always 6 moves; 6 levels. The human read these only after the plan was merged. He later said, correctly, that these were the model's decisions, not his.

## The builder phase (four issues)

| Piece | Builder | Attempts | Cost | Result |
|---|---|---|---|---|
| rules (#110) | Gemini Flash-Lite, 3 runs | 9 attempts, all failed | $0.045 | Three draft PRs (#115, #116, #117), closed. The strict tests caught real bugs: a tab accepted as a space, a blank line inside the grid accepted, an Arabic-Indic digit accepted as a number. |
| rules (#110) | DeepSeek flash | 3 of 3 (attempts 1 and 2 failed ruff) | $0.017 | PR #119, merged. The first run on DeepSeek logged one attempt ($0.005); its push to GitHub was rejected (transient), so the job was rerun, and the rerun is PR #119. |
| solver (#111) | DeepSeek flash | 1 of 3 | $0.003 | PR #120, merged |
| levels (#112) | DeepSeek flash | 1 of 3 | $0.004 | PR #121, merged |
| session (#113) | DeepSeek flash | 1 of 3 | $0.005 | PR #122, merged |

Builder total: $0.079 (Gemini $0.045 of it, spent on code that was never used). Reviewer (Claude Haiku) on the four builder PRs: $0.010.

## What changed in the factory during this game

- Errors in the planner now show what the model returned, and every file step retries once when the reply cannot be read (PRs #106 to #108).
- Builder retries and an **automatic fallback**: if the builder's provider stays unavailable after its retries (503, 429, 5xx), a second model is used for that attempt, and the PR says so. It was built because Gemini returned 503 for two days. It has not yet been used in a real run: when it merged, Gemini was answering again. Mistakes (400, bad key) and timeouts are never rerouted (PR #114).
- The builder is now DeepSeek flash and Gemini is the fallback (PR #118), because of the three failed Gemini runs above. This is a recorded decision from one piece, not a general verdict on Gemini.

## What the reviewer got wrong

The reviewer (Claude Haiku 5.5) answered REQUEST CHANGES on three of the four builder PRs. All three were false alarms, checked against the spec and the code:
- #119: said `serialize` drops the chosen operators. The spec says it ignores them on purpose, and a test checks that.
- #120: five doubts about the solver. All five match the spec's Solver section.
- #122: said a key could crash the game. No such path exists: the cursor is in range, and the same-operator case is skipped before `apply`.

In each case the reviewer said itself that the spec and the test files were not in its context. #121 got APPROVE with three minor notes. Reading: the reviewer judges only what it is shown. A likely fix is to include the spec in its context; that is not done. Timing: for #119 I checked the spec before the human merged. For #122 the human merged first, and I checked the crash claim afterwards. In both cases the green tests and CI, not the reviewer, are what protected the code.

## Honest limits

- One game from one messy input. No success rate.
- The Gemini failure is one piece, three runs. The DeepSeek success is four pieces. Different models, same issues, but no controlled comparison, and DeepSeek also needed three attempts on the rules piece.
- The planner's missing line breaks happen intermittently and are hidden by a retry, not understood.
- The fallback is tested only with fake providers, not against a real outage.
- Fun was not measured. The human's words after playing: it is fun, but the games are not really fun, and he did not understand 100% of what we did. The factory is built for puzzle correctness, not for fun.
- The terminal shows no game title: the screen redraw paints over it. Known, not fixed.

## What the human did

Wrote the idea; read and merged every PR; applied the `approved` label to each issue; played the game. No edit to the plan, no edit to game code.
