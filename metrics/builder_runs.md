# Builder runs (real model, real repo)

One section per issue the factory built. Numbers come from the PR body, the cost log and GitHub timestamps.
Definitions: SPEC.md section 7.

## Run 1: issue #20 "Sokoban rules" -> PR #21 (2026-12-05)

| Item | Value |
|---|---|
| Builder model | gemini-3.1-flash-lite (free tier; cost shown is the virtual price) |
| Attempts | 3 of 3 (attempts 1 and 2 failed the rule tests; attempt 3 passed all 43 rule tests, ruff on its file, mypy) |
| Builder cost | $0.010049 (13.1K tokens in, 4.0K out) |
| Reviewer cost (Claude Haiku 5.5, 2 reviews of the same diff) | $0.002719 |
| Cost of the merged PR (builder + reviews) | $0.012768 |
| Issue labelled `approved` to PR opened | 39 s |
| Issue labelled to merge | 23 min (includes the CI failure below and human review) |
| First-attempt CI pass | **No.** CI failed on one ruff import-order error |
| Human interventions | 1 fix PR (#22) written with the assistant, plus one "update branch" |
| Final size | 1 file, 145 lines |

### What the first run taught us (all fixed or recorded)

1. **The builder's "ALL CHECKS PASSED" was wrong for CI.** It only linted its own file; CI lints the whole repo.
   The failing line was in the human-written test file (import order changed once `rules.py` existed). Fixed in #22:
   ruff first-party modules are pinned, and the builder now runs `ruff check .` and `mypy` on the whole repo.
2. **The 43 rule tests passed, but the code has a rule bug.** `deserialize` drops rows that contain only spaces,
   so a level with an all-floor row in the middle loses a row (height 4 instead of 5). GAME_SPEC.md says only
   leading/trailing blank lines are ignored. Verified by running the merged code. **The tests did not cover this case;
   the reviewer found it.** The merge happened before this was understood, so main contains the bug until the fix issue lands.
3. **The reviewer only sees the diff.** It wrongly said "no tests in the diff" and could not check the Game interface.
   Of ten findings in review 1, one was a real rule bug, several were style/duplication notes, and two were
   false alarms caused by missing context. Next improvement: give the reviewer the spec and test file names.
4. **Free-tier Gemini has no real cost**, so the cost per accepted solution here is a virtual number.

### Honest reading

Cheap model + strict judges produced working-to-spec code for about a cent, but the judges were not strict enough,
and CI plus the cross-family reviewer each caught a problem the builder's own gate missed. That is the factory
working as designed, and also a measured reminder that passing tests is not the same as correct.

## Runs 2 to 4 (2026-12-05)

| Run | Issue -> PR | Builder attempts | Builder cost | Reviewer cost | CI first try | Human interventions |
|---|---|---|---|---|---|---|
| 2 | #24 rules bug (all-space rows) -> #25 | 1 of 3 | $0.003649 | $0.000729 | pass | 1 commit: regression test added by hand (fails on old code, passes on fix) |
| 3 | #27 generic search -> #29 | 2 of 3 (attempt 1 failed mypy) | $0.002890 | $0.000715 | pass | none |
| 4 | #28 Sokoban solver -> #30 | 1 of 3 | $0.001605 | $0.000727 | pass | none |

Judges for runs 3 and 4 (25 tests incl. a brute-force "nothing shorter exists" check) were merged before the builder ran.
All three PRs were merged by the human after reading the code and the review. Month total logged: about $0.035 of the $15 warn level.

### Reviewer quality, measured on these PRs

- **Run 2:** useful minor point (empty interior lines behaviour changed too, which matches the spec), the rest style.
- **Run 3:** one real efficiency finding (start state not marked visited: one repeated expansion, wrong state count by one, answers correct). Not fixed; recorded here as a small follow-up.
- **Run 4:** one false claim (said `None` also means "limit hit"; it raises `SearchLimitError`). About 7 of 8 points were "I cannot see file X" or "no tests in the diff".
- **Cause:** the reviewer only saw the diff. Fix (this PR): `factory/review_context.py` adds the file list, GAME_SPEC.md files, the full changed files and related tests, and the prompt now forbids guessing about unseen files. **Not re-benchmarked yet**; the effect is measured on the next PRs (count of findings that are context gaps).

## Run 7: bug batch (2026-12-05), the first runs that edit existing files

Four small known bugs (Esc swallows the next key, level names not validated, search counts the start state twice, Ctrl-C traceback). Judges first (PR #44, checked with a throwaway reference fix and 8 deliberately wrong versions); markers `xfail` kept CI green while the bugs existed, and the builder treats `xfailed` like `skipped`.

| Issue | What | Attempts | Builder cost | Outcome |
|---|---|---|---|---|
| #45 | all four bugs, files to edit not shown as context | 3 of 3 | $0.017961 | 10 existing tests broken: the model rewrote whole files blind. **Our mistake in the issue.** |
| #47 | all four bugs, existing files shown | 3 of 3 | $0.021153 | 2 of 4 right; wrong again: start state counted twice, `ESC [ Z` gave the Z back |
| #49 (A) | level names + Ctrl-C | 1 of 3 | $0.003968 | **Passed**, smallest possible diff; Ctrl-C checked in a simulated terminal (exit 0, no traceback; old code exit 1) |
| #50 (B) | key reader + search start state | 3 of 3 | $0.011279 | search right; key reader wrong in one case |
| #53 (B, sharper issue with the design written out) | same | 3 of 3 | $0.011267 | search right, ESC-ESC case right, but `ESC [ Z` gave the Z back again |

Total builder spend on the batch: about $0.066. A human finished #53's PR (#54) by deleting two lines.

### What it shows

1. **Context is part of the spec.** A builder only sees the files listed as context; to edit a file it must be listed, otherwise it rewrites it from nothing. Fixed in how issues are written (not in code).
2. **Splitting helped.** Four fixes in one issue failed twice; the same two fixes as a small issue passed on attempt 1.
3. **The cheap model has a stubborn blind spot.** On 6 attempts over 2 issues it never got `ESC [ Z` right even with the rule written in the issue; it passed the tests it was told about one at a time but regressed another. A stronger model (the unwired `escalation` role) is the designed answer; not used here.
4. **Cost ratio:** about $0.07 of model spend against much more human and assistant effort (writing and validating judges, rewriting issues). That is the honest price of the process, to be compared with Lights Out.
5. **Judges for bug fixes:** `xfail` + "builder rejects xfailed" works; markers removed after merge (PR following this one).

## Lights Out (2026-12-05): the second game, built without touching `engine/` or `factory/`

Judges first (PR #56): spec, 6 levels (minimums confirmed by brute force over every set of presses), 115 tests. Checked with a throwaway reference implementation (all pass) and 26 deliberately wrong versions (all caught). Then four builder issues, one piece each, each merged by the human before the next.

| Issue -> PR | Piece | Attempts | Builder cost | Notes |
|---|---|---|---|---|
| #58 -> #59 | rules | 2 of 3 | $0.005123 | read by hand: matches the spec; one gap in the *judges*: a blank line inside a level is silently skipped, the spec allows blank lines only at the start and end (no test covers it) |
| #60 -> #61 | solver | 2 of 3 | $0.003159 | the first workflow run built fine but GitHub rejected the push of the new branch (once, unexplained); re-run worked and was charged again |
| #62 -> #63 | levels | 1 of 3 | $0.002643 | no import from `games.sokoban` although the Sokoban file was shown as a style model |
| #64 -> #65 | session + `__main__` | 2 of 3 | $0.007815 | played in a simulated terminal: keys, frame, Ctrl-C exit 0 |

Total builder spend for the game: about $0.019 (plus one repeated run, about $0.003). Full test suite after merge: 447 passed. Changes to `engine/` or `factory/` needed by this game: none. Human code fixes: none.

### What it shows, and what it does not

1. **The factory generalises to a second game** for the same kind of money: cheap model, strict judges, small pieces, human merges. Every piece passed on attempt 1 or 2.
2. **The lessons of the Sokoban bug batch were applied** (new files only, existing files shown as context, one piece per issue, exact words and frames in the spec) and removed the failures seen there.
3. **Honest limits.** Lights Out is a simpler game than Sokoban (no walls, no boxes, small state space), and the judges were written by an assistant that had just finished Sokoban, with a reference implementation at hand. This shows the process transfers; it does not show that a harder game would go as smoothly.
4. **The expensive part is still the judges**: spec, level pack, 115 tests and 26 mutation checks cost far more effort than the $0.019 of model calls.
5. **Reviewer:** on the big judges PR the Reviewer returned no text (4096 output tokens eaten by hidden thinking); fixed by raising the cap to 12000 (PR #57).

## Lights Out, bigger boards (2026-12-05, late evening)

Request: "the boards are too small". Changes: the solver moves from a search to algebra over GF(2) (instant up to 9x9) and three 5x5 levels are added. As with the Sokoban bug batch, the judges came first (PR #68: spec, 3 levels whose minimums are confirmed by an independent combination search, tests marked `xfail` until the fix lands; checked with a throwaway reference and 9 wrong versions, 2 of which survived at first because the tie tests contained no ties, so tie levels were added).

| Issue -> PR | Attempts | Builder cost | Outcome |
|---|---|---|---|
| #69 -> #70 | 3 of 3 | $0.012316 | Correct algebra, correct minimums on all 5x5 levels and the 9x9 test. Failed one rule on all three attempts: among equal-sized solutions pick the smallest row-major tuple (it compared bit masks as integers, a different order; 6 of 400 random 4x4 boards differ). The first two attempts also failed ruff. A human changed the comparison in a few lines. |

### What it shows

1. **Same pattern as `ESC [ Z`:** the cheap model gets the main idea right and misses one precisely stated detail that only a targeted test catches. Both times the judges did their job; the fix needed a human.
2. **A judge gap closed by a mutation check**, not found by the builder: ties had to exist in the tests before a wrong tie rule could be caught.
3. **Cost:** $0.012 of model calls for a change that took far more effort in spec, levels and tests. The request was one sentence; turning it into judges is the part that is not automated yet.
