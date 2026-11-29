# GitHub Actions workflows

| Workflow | Starts when | What it does today |
|---|---|---|
| `ci.yml` | every PR and every push to `main` | ruff, mypy, pytest. Job name: `checks` (required by the `protect main` ruleset). |
| `reviewer.yml` | a PR is opened, updated or reopened | One reviewer-role model call on the PR diff, posts a comment with the cost. |
| `builder.yml` | you add the label `approved` to an issue | One builder-role model call, posts an implementation **plan** as a comment. It does not write code or open PRs yet. |

Both factory workflows use the **mock** provider until milestone M0 chooses real models, so they cannot spend money yet.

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
