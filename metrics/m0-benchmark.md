# M0 builder benchmark: results (2026-11-29)

Status: first results (builder and reviewer), small samples, not yet independently reviewed. Raw rows: `m0_runs.csv` and
`costs.csv` on the `cost-log` branch. Method and limits: `docs/m0_runner.md`, `docs/M0_BENCHMARK_PLAN.md`.

## Question

Which cloud model should be the factory's default **builder**, judged by **cost per accepted
solution**? A run is accepted when the model's code passes the hidden tests. The builder passes M0 if at
least 70% of its runs are accepted.

## Setup in one paragraph

Each model gets the same task statement and visible tests. It has up to 3 attempts, using only feedback
from the visible tests. The hidden tests run once on the final code, in a subprocess with a clean
environment. `ruff` and `mypy --strict` are recorded but do not decide acceptance. Cost is tokens times
the list price in `config/prices.toml`, rounded up. Total M0 spend so far: **$0.37 of the $3.00 cap**.

## Results on the hard tier (T4 shortest-solution solver, T5 dead squares)

| Model | Task | Runs | Accepted | First attempt | Cost per accepted | Avg output tokens | Avg seconds |
|---|---|---|---|---|---|---|---|
| Gemini 3.1 Flash-Lite | T4 | 12 | 12 | 12 | $0.0010 | 358 | 4 |
| Gemini 3.1 Flash-Lite | T5 | 12 | 12 | 11 | $0.0015 | 767 | 5 |
| Claude Haiku 5.5 | T4 | 7 | 6 | 6 | $0.0014 | 1,985 | 12 |
| Claude Haiku 5.5 | T5 | 7 | 7 | 7 | $0.0009 | 1,494 | 10 |
| DeepSeek flash, 8,192 output cap | T4 | 7 | 2 | 0 | $0.099 | 22,342 | 154 |
| DeepSeek flash, 8,192 output cap | T5 | 7 | 7 | 7 | $0.0053 | 4,111 | 27 |
| DeepSeek flash, 32,000 output cap | T4 | 3 | 3 | 3 | $0.027 | 21,943 | 141 |

Easy tier (T1 to T3) was run on DeepSeek only, 1 run each, all accepted at about $0.001 to $0.006. It
did not separate models, so Gemini and Haiku were not run on it.

## What the results show

1. **All three models can solve the hard tasks.** Every model reached at least 70% accepted runs on both
   tasks once DeepSeek's output cap was raised. At the 8,192 cap DeepSeek was at 29% on T4 (2 of 7).
2. **The DeepSeek T4 failures were mostly our cap.** In 5 of 7 runs every call ended at exactly 8,192
   output tokens with no code block. Hidden thinking tokens count as output. With a 32,000 cap, 3 of 3 runs
   passed. One of those used 28,487 tokens, so some runs may still run out of room.
3. **Cost differs by an order of magnitude, correctness barely does.** DeepSeek writes 20,000+ tokens per
   T4 answer, Gemini about 350. On T4, DeepSeek costs about 27 times more than Gemini per accepted
   solution and takes 30 to 40 times longer.
4. **Style failures are cosmetic so far.** Gemini fails `ruff` in 24 of 24 runs, always rule I001 (import
   order), occasionally SIM102 or F841. Haiku failed `mypy --strict` in 2 of 14 runs and `ruff` in 1.
   DeepSeek failed `mypy` in 2 of 3 runs at the 32,000 cap. An automatic `ruff --fix` before CI would
   remove the import-order cases.

## Results of the reviewer test (6 seeded bugs, 2 clean diffs, one pass each)

Each reviewer saw the task statement, the unchanged given files and a diff, never the tests. A bug counts
as *located* if the verdict is REQUEST CHANGES and the reply names the function that holds the bug
(keyword match). Pass rule: at least 5 of 6 located and at most 1 false alarm.

| Reviewer | Bugs flagged | Bugs located | False alarms | Cost per review | Rule |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | 6 of 6 | 6 of 6 | 1 of 2 | $0.0006 | pass |
| DeepSeek flash | 6 of 6 | 5 of 6 | 0 of 2 | $0.0028 | pass |
| Gemini 3.1 Flash-Lite | 6 of 6 | 4 of 6 | 0 of 2 | $0.0005 | fail |

Haiku located every bug but flagged one harmless rewrite; DeepSeek never raised a false alarm but costs
about 4.5 times more; Gemini flagged every bug but its replies are very short (36 to 146 tokens) and named the
location in 4 of 6. The replies were not saved, so the reason for each miss or false alarm is unknown.
Total M0 spend after both tests: $0.40 of the $3.00 cap.

## Limits of this evidence

- **Small samples.** 3 to 12 runs per cell. A pass rate of 6 of 7 and one of 12 of 12 are not
  distinguishable. Two hard tasks in one game (Sokoban) say little about other tasks.
- **Reviewer test is one pass of eight cases.** The bugs are mutations of reference code, not bugs a model
  wrote, and the location check is a keyword match.
- **Hidden tests are unreviewed.** Claude drafted them and checked them with a mutation set (31 mutants,
  all caught). No human or second model has reviewed them yet. The T4 expected move counts need the same
  independent check.
- **Meters not yet reconciled.** Our token counts matched DeepSeek's own meter earlier. Anthropic's usage
  page showed no data a few hours after the Haiku runs ("can take a few hours"). Google's was not checked.
  Until both match, treat Haiku and Gemini costs as our calculation, not a confirmed bill.
- **Prices are partly unverified.** Haiku ($0.10 in / $0.50 out per Mtok under 100K prompt tokens) and
  Gemini Flash-Lite ($0.25 / $1.50) came from third-party pages and a search snippet, not read on the
  official pages by a human. Google changes some Gemini prices on 2026-12-01. DeepSeek uses peak cache-miss
  prices, which can only overestimate. On Gemini's free tier the real charge is $0; the logged cost is
  virtual.
- **Free-tier data use.** Google may use free-tier prompts to improve its products. Acceptable for this
  public repository, not for private code.
- **Model code is run without network isolation** (documented limitation of the runner).
- **One prompt, no tuning.** All models got the same system prompt. A model might do better with a
  different one.

## Recommendation (provisional) and what was adopted

| Role | Model | Why |
|---|---|---|
| Builder | Gemini 3.1 Flash-Lite | correct on every hard-tier run, about $0.001 per accepted solution |
| Reviewer | Claude Haiku 5.5 | cheapest reviewer that passed; different family from the builder |
| Second reviewer for risky changes | DeepSeek flash | no false alarms, but 4.5 times the cost; not wired in yet |
| Escalation | Claude Sonnet 5.5 | **not benchmarked**; chosen as a stronger model from the same provider |

Claude Haiku 5.5 is the alternative builder (6 of 7 on T4, 7 of 7 on T5). DeepSeek flash is not used as a
builder on tasks like T4 while it spends this many thinking tokens. `config/roles.toml` now holds these
choices. Before relying on them: review the hidden tests independently, reconcile the Anthropic meter,
and repeat with a larger sample on a second game.

## Not done yet

- Escalation model candidates (Claude Sonnet or Opus) have not been benchmarked.
- A repeat of the reviewer test with saved replies, to see why misses and false alarms happen.
- Optional extra candidates (for example Qwen via Alibaba).
