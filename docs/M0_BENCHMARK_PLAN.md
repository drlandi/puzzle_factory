# M0 Model Benchmark and Budget Plan (v0.1, draft)

Companion to SPEC.md (v0.2). Purpose: choose the builder, reviewer and escalation models by measured **cost per accepted result**, not by list price, and prove the budget guard works before real work starts.

Price snapshot date: 2026-11-11. All prices are USD per million tokens (input / output) and were read from third-party summaries of provider pricing pages dated Sep to Oct 2026. **They must be re-checked in each provider's console before any run.** Providers reprice often.

## 1. Candidate models (starting list, not a decision)

| Role | Candidate | Approx. price in / out | Notes |
|---|---|---|---|
| Builder | Claude Haiku 5.5 | 0.10 / 0.50 (prompts up to 100K; 5x above) | Cheap, but cost jumps past 100K-token prompts |
| Builder | DeepSeek V4.x Flash | 0.14 to 0.30 in / 0.28 to 1.20 out | **Sources disagree**; peak and off-peak rates differ (off-peak is half). Verify in DeepSeek's console |
| Builder | Qwen3.8 Flash (Alibaba Model Studio, Singapore) | 0.15 / 0.47 | Qwen3-Coder-Flash is a coding-specific option at about 0.30 / 1.50 |
| Builder | Gemini 3.1 Flash-Lite | 0.25 / 1.50 | Check whether newer Gemini models have replaced it |
| Reviewer | Gemini 3 Flash | 0.50 / 3.00 | Different family from a Claude or DeepSeek builder |
| Reviewer | Qwen3.7 Plus | 0.40 / 1.60 | Alternative family |
| Reviewer / planner | Claude Sonnet 5.5 | 2.00 / 10.00 | Strong, but 20x the cost of a cheap builder |
| Escalation | Claude Opus 5.5 or Gemini 3.1 Pro | 4 / 20 or 2 / 12 | Only after the builder fails twice |

Rule: reviewer must be a **different model family** from the builder.

## 2. Illustrative cost per call

Assumption (for scale only): 100K input tokens, 20K output tokens per call. Real agent loops make several calls with growing context, so real cost per PR is likely several times higher; the benchmark measures it.

| Model | Cost per call |
|---|---|
| Claude Haiku 5.5 | about $0.02 |
| DeepSeek V4.x Flash | about $0.02 to $0.05 |
| Qwen3.8 Flash | about $0.02 |
| Gemini 3.1 Flash-Lite | about $0.06 |
| Gemini 3 Flash | about $0.11 |
| Qwen3.7 Plus | about $0.07 |
| Claude Sonnet 5.5 | about $0.40 |
| Claude Opus 5.5 | about $0.80 |

Takeaways: (1) among the cheap tier the price differences are small, so quality and retry rate decide; (2) a Sonnet-class **reviewer can cost 20x the builder** and dominate the budget; (3) at $15 per month the budget supports dozens of PR attempts, not hundreds, if reviews use a strong model.

## 3. Benchmark tasks (human-written acceptance tests, hidden from the models)

All three are small Sokoban-core tasks with a written `GAME_SPEC.md` excerpt as input:

- **T1 Parse:** parse a level string into a typed state; reject malformed levels with specific errors.
- **T2 Move:** apply a move following the rules (push one box, never two, no pushing into walls); detect the win condition.
- **T3 Undo:** add undo with a property test that `undo(move(s)) == s` for generated move sequences.

Tests are written by the human before any model run and are not shown to the builder. Each task also has a "visible" test set the builder may run.

## 4. Builder protocol

- Candidates: 4 builders, 3 tasks, **3 runs each** = 36 runs.
- Identical prompt, identical harness, fixed attempt limit (max 3 attempts per run), fixed token cap per run.
- Record per run: input and output tokens, cost, attempts used, wall time, ruff and mypy result, visible tests passed, **hidden tests passed**, and any edits the model tried to make to protected files.
- Primary metric: **cost per accepted solution** (total cost of all runs / number of runs that pass the hidden tests). Secondary: first-attempt pass rate and run-to-run variance.
- Selection rule: choose the cheapest builder whose hidden-test pass rate is at least 70 percent across the 9 runs. If none qualifies, pick the best pass rate and raise the escalation tier. Thresholds are placeholders to be confirmed by the owner before running.

## 5. Reviewer protocol (seeded-bug test)

- Take a correct implementation that passes all tests. Create 6 variants, each with one known injected bug (for example: allows pushing two boxes, off-by-one in a wall check, win check ignores one box), plus 2 clean variants.
- Each candidate reviewer reviews all 8 as a PR diff with the standard review prompt.
- Metrics: detection rate on the 6 bugged variants, false-alarm rate on the 2 clean ones, cost per review.
- Selection: the cheapest reviewer from a different family than the chosen builder that detects at least 5 of 6 with at most 1 false alarm.

## 6. Spending controls (set up before the first paid run)

1. Create one API key per provider. Put each in GitHub Secrets, never in code.
2. Use prepaid credit or a provider-side monthly limit where the provider offers one, so a bug cannot overspend.
3. Implement `metrics/costs.csv` logging and the $15 warning / $20 shutdown guard from SPEC.md section 6, then **test the guard with a deliberately low fake limit** before the benchmark.
4. Benchmark budget cap: **$3 total** for the whole of M0 benchmarking. Run the cheapest builders first and stop early if the cap is near.
5. Check free allowances: Alibaba Model Studio gives new accounts a free token quota per model on the Singapore endpoint for 90 days; Gemini has a free tier but free-tier data may be used by the provider; for a public repository this is acceptable. Check whether any Claude plan you hold includes API credits (Anthropic announced monthly API credits for some higher subscription tiers in Oct 2026); the chat subscription itself does not pay for API calls.

## 7. Escalation policy

Builder fails hidden or CI tests twice on the same issue: re-run once with the escalation model, flag the issue `escalated`, and log the extra cost. Two escalated failures: stop and notify the human; do not loop.

## 8. Output of M0 benchmarking

A one-page results table committed to `metrics/m0-benchmark.md`: models chosen for builder, reviewer and escalation; measured cost per accepted solution; reviewer detection rates; total benchmark spend; and what surprised us. Negative results (for example "the cheapest model failed all hidden tests") are recorded as-is.

## 9. Open decisions for the owner

1. Confirm the 70 percent and 5-of-6 thresholds, or change them.
2. Confirm the $3 benchmark cap.
3. Which provider accounts you are willing to create (Anthropic API, Google AI Studio, DeepSeek, Alibaba Model Studio).
4. Whether Qwen traffic through Alibaba's Singapore endpoint is acceptable for you (data leaves your country; code is public anyway).

## Sources (price snapshot)

- Claude pricing summaries: apidog.com Claude Sonnet 5.5 and Haiku 5.5 pricing posts; mixed-news.com Haiku 5.5 launch coverage (Oct 2026).
- Gemini: benchlm.ai Gemini API pricing hub (July 2026); morphllm.com Gemini pricing (Oct 2026, mentions newer models).
- DeepSeek: developer.puter.com (Oct 2026), cloudzero.com, mem0.ai; official page: api-docs.deepseek.com/quick_start/pricing.
- Qwen: usagepricing.com Alibaba Model Studio summary; cloudzero.com Qwen pricing; developersdigest.tech Qwen3-Coder-Flash; official: alibabacloud.com/help/en/model-studio/pricing.
