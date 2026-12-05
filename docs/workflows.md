# GitHub Actions workflows

| Workflow | Starts when | What it does today |
|---|---|---|
| `ci.yml` | every PR and every push to `main` | ruff, mypy, pytest. Job name: `checks` (required by the `protect main` ruleset). |
| `reviewer.yml` | a PR is opened, updated or reopened | One reviewer-role model call on the PR diff, posts a comment with the cost. |
| `builder.yml` | you add the label `approved` to an issue | One builder-role model call, posts an implementation **plan** as a comment. It does not write code or open PRs yet. |
| `smoke.yml` | you press **Run workflow** (manual only, `main` only) | One tiny call (a few dozen tokens) to the real `deepseek-flash` model using the `DEEPSEEK_API_KEY` secret. Logs the cost and prints it in the run summary. |
| `m0_builder.yml` | you press **Run workflow** (manual, `main` only) | The M0 builder benchmark for one role (see `docs/m0_runner.md`). Spends real money: cents. |

Since 2026-11-29 the **Reviewer** workflow (Claude Haiku 5.5) and the **Builder** workflow (Gemini 3.1 Flash-Lite) call real models and spend real money, a fraction of a cent per run, limited by the router's budget guard ($15 warn, $20 stop). The Builder still only posts an implementation plan; writing code and opening a pull request is not built yet. `smoke.yml`, `m0_builder.yml` and `m0_reviewer.yml` call real providers only when you start them by hand. Tests use `config/roles_mock.toml`, which cannot spend money.

## Smoke test: what it proves and what it does not

It proves that the secret, the price entry in `config/prices.toml` and the cost log work together on a real provider. After it runs, compare the logged cost (run summary, or `costs.csv` on the `cost-log` branch) with the balance change on platform.deepseek.com -> Usage. A tiny call costs a fraction of a cent, so compare the *tokens* too.

It does not prove model quality (that is the M0 benchmark), and it does not prove that thinking-mode token counts match: DeepSeek may count hidden reasoning tokens inside `completion_tokens`. If the logged output tokens differ from the Usage page, we fix the adapter before any real benchmark.

The price recorded for `deepseek-flash` is the **peak-hours, cache-miss** price, which can only overestimate. It was taken from third-party price pages because the official page could not be opened when it was written, so it is marked for human verification in `config/prices.toml`.

## Cost log between runs (decision)

Each Actions run starts on an empty machine, so the cost log cannot live there. It lives in a
file `costs.csv` on a dedicated branch called **`cost-log`**.

- `scripts/cost_log.sh fetch` downloads the branch (or creates it on the first run).
- The router appends rows to that file during the run.
- `scripts/cost_log.sh publish` commits and pushes the file back.
- The `protect main` ruleset targets only the default branch, so the workflows may push to `cost-log`.
- A `concurrency` group (`factory-cost-log`) makes factory jobs run one at a time, so two runs never write the log together.

Why not commit the log to `main`? Because `main` is protected: every change needs a PR.
Why not an Actions artifact? Artifacts expire and cannot be appended to across runs.

## Safety design

- The factory code that runs is the code on `main` (base commit), not the code inside the PR. A PR cannot edit the budget guard and then run the edited guard with your keys.
- The PR diff is only read as text. Prompt injection inside a diff can change what the model *says*, but the workflow only posts a comment; it has no tool to change code.
- Forked PRs are skipped. Issue workflows start only on a label that someone with write access adds.
- Permissions are minimal: `contents: write` (needed for the `cost-log` branch) and one of `pull-requests: write` / `issues: write`.
- Issue text reaches the shell through environment variables, never pasted into the script text.

## Known limitations (honest list)

1. **This PR's own review is skipped.** The reviewer runs the code from `main`, and `main` has no `factory/cli.py` until this PR is merged. The workflow detects that and exits green with a message.
2. **A job waiting in the concurrency group can be dropped.** GitHub keeps one running and one pending job per group; extra pending runs are cancelled. A dropped review costs nothing; re-run it by pushing again.
3. **If the push of the cost log fails after a paid call, that call is not recorded.** The provider-side spending limit is the real backstop, as already stated in `docs/model_router.md`.
4. **`cost-log` history is public** (the repo is public). It contains only timestamps, PR/issue numbers, model names, token counts and costs.
5. **Nothing here was run on real GitHub yet.** The CLI and the cost-log script are tested locally (script against a local bare git repo). The YAML parses, but the first real run happens after merge.
6. **The reviewer and builder prompts are first drafts**; they will be tuned in M0 with real models.

## CI on factory branches (tested 2026-11-30)

A pull request opened by a workflow with the built-in token does not start CI by itself. GitHub creates the
`pull_request` runs of CI and Reviewer but holds them in "action required" until a maintainer approves them.

Tested with a throwaway workflow (PR #16, since closed):
- A manually dispatched `ci.yml` run on the branch passed, but it did **not** satisfy the required check `checks`.
  The pull request stayed blocked ("Expected, waiting for status to be reported"). Dispatch is therefore not used.
- After the maintainer clicked **Approve workflows to run** on the pull request, CI and Reviewer ran, `checks`
  turned green and Merge became available.

Rule: every factory-opened PR needs one extra click, **Approve workflows to run**, before checks run. This is
part of the human review step; no token or bot account is needed. The setting "Allow GitHub Actions to create
and approve pull requests" must stay ticked. Approving runs the PR's own workflow files, so look at the diff first.

## Reviewer context (added 2026-12-05)

The reviewer gets the diff plus a CONTEXT block built by `factory/review_context.py` from the PR checkout, read as
data and never executed: the list of files, every `GAME_SPEC.md`, the full current text of changed Python files
outside `tests/`, and tests whose file name contains a changed module's name. Limits: 12,000 characters per file,
30,000 in total, and the whole reviewer input is still capped at 60,000 characters (the diff comes first, so a very
large diff pushes the context out). Reason: in builder runs 1 to 4 most reviewer findings were "I cannot see the tests
or the other file". The workflow only adds the context when the base branch already contains the module.

## Independent spec review (added 2026-12-05)

`spec_review.yml` (manual, main only) sends `GAME_SPEC.md`, `engine/base.py` and every judge test to the role
`second_reviewer` (DeepSeek flash: a family that neither builds nor does the normal review) with the prompt in
`prompts/spec_review.txt`, and posts the findings as a comment on the issue number you type. One call, about a cent.
Purpose: the specs and tests were written with the same assistant family as the main reviewer, so this is a check
against shared blind spots. Findings are read by a human; nothing is changed automatically.

`factory.cli review/build` now load only the provider of the role they call, so adding the DeepSeek provider to
`config/roles.toml` does not require the DeepSeek key in the Builder or Reviewer workflows.
