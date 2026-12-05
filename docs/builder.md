# The code builder

Added 2026-11-30. The builder turns an approved issue into a pull request. It is deliberately small and strict.

## How to write an issue the builder accepts

The first line is the title. Then three bullet lists under these exact headings:

```
## Files to write
- games/sokoban/rules.py

## Context files
- games/sokoban/GAME_SPEC.md
- engine/base.py

## Tests that must pass
- tests/games/sokoban/rules/test_rules.py
```

- **Files to write**: the only files the model may create. Allowed: `.py` and `.md` files under `engine/`, `games/`,
  `generators/`. Never allowed: `engine/base.py` (the Game interface), tests, `.github/`, `config/`, `factory/`, `scripts/`.
  An issue that lists a forbidden path is refused before any money is spent.
- **Context files**: read-only files shown to the model (rules, interfaces). Each is cut at 20,000 characters.
- **Tests that must pass**: tests that already exist on `main`. The model sees them but cannot change them.
  They are the judge, so a human writes or approves them first.

## What happens

1. You add the label `approved`. (`builder.yml`)
2. The model gets the issue, the context files and the tests, and must reply with `FILE: <path>` plus a code block per file.
3. The files are written; `ruff check --fix` repairs cosmetic lint (M0 showed Gemini Flash-Lite fails import order
   24 of 24 times); then ruff, mypy and the named tests run in a **clean environment** (no API keys, no tokens, 120 s limit each).
4. If something fails, the model gets the failure text and tries again. **Maximum 3 attempts.** Every call is logged
   and counted against the budget guard.
5. A pull request is opened: normal ("Closes #N") if everything passed, **draft** if not. The body states attempts,
   tokens and cost per attempt, plainly.
6. You click **Approve workflows to run**, CI and the Reviewer run, you review and merge.

## Honest limits

- No escalation to a stronger model yet (planned: Sonnet 5.5 after failed attempts).
- Only one model reviews; the second reviewer (DeepSeek) is not wired in.
- The model's code runs on the runner with no network isolation. Only the step that runs it has no GitHub token.
- `engine/base.py` is protected by this code only; CODEOWNERS is not set up yet.

## Judges for a bug fix (xfail)

A judge test for code that already exists cannot be skipped until the module exists, and it would turn CI red if it simply failed. So it is marked `@pytest.mark.xfail(strict=False)`: CI stays green while the bug exists, and once the fix lands the test passes (xpassed). The builder treats `xfailed` in the test output like `skipped`: not good enough. After the fix is merged, a human removes the markers in a small PR.
