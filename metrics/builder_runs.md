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
