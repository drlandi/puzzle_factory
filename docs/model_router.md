# Model router

One entry point, `Router.call(role, prompt, ref=...)`, that lets every other part of the factory ask for "the builder" or "the reviewer" without knowing which model or provider that is.

## What it does on every call

1. Looks up the **role** in `config/roles.toml` (unknown role: refused).
2. Finds the role's **provider** adapter (missing: refused).
3. Requires a **price** for the model in `config/prices.toml` (missing: refused, never logged as $0).
4. Estimates the call's **worst-case cost** (estimated input tokens plus the role's `max_output_tokens`) and asks the **budget guard**:
   - month total at or above the hard stop: refused;
   - month total plus worst case above the hard stop: refused.
5. Checks the **per-run token cap**.
6. Only now calls the provider.
7. Computes the real cost from the tokens the provider reports (rounded **up** to a millionth of a dollar), appends a row to `metrics/costs.csv`, and flags a **warning** if the month total is at or above the warning amount.

Nothing is sent to a provider unless steps 1 to 5 pass. The tests prove this with a spy provider.

## Rules enforced on config load

- `warn_usd` must be lower than `stop_usd`.
- The `reviewer` role must come from a **different model family** than the `builder` role (SPEC section 5).
- Real providers must name an environment variable for the API key; keys never live in files.

## Swapping a model

Edit the role's `model` line in `config/roles.toml`, add a price row in `config/prices.toml`, and add an adapter only if the provider is new. DeepSeek and Qwen both fit the `openai_compat` adapter.

## Protected paths

`config/`, `factory/config.py`, `factory/costs.py` and `factory/budget.py` are in `.github/CODEOWNERS`: they are the money and safety rules, so agents may not change them without human approval.

## Known limitations (read before trusting it)

1. **Spend is only summed from one CSV file.** The guard sees whatever `metrics/costs.csv` the run can read. In GitHub Actions every run starts from a fresh checkout, so cross-run totals need a persistence decision (for example, committing the log from a bot account to a dedicated branch, or storing it elsewhere). That is the next PR. Until then, **the provider-side spending limits described in M0_BENCHMARK_PLAN.md section 6 are the real backstop.**
2. **Parallel runs can race.** Two jobs reading the same total at the same moment can both pass the check. Low risk at our scale; relevant once workflows run in parallel.
3. **Failed calls are not logged.** If a provider bills us for a request that then errors, we do not know the amount. Again: provider-side limits are the backstop.
4. **Input tokens are estimated before the call** (about 3 characters per token, deliberately high). Real usage is read from the provider afterwards.
5. **The three real adapters follow each provider's documented API but have never been called live.** They are tested with a fake HTTP function. The first real call is in the M0 benchmark; a mismatch will surface as a `ProviderError`. No prompt caching is used, because cached tokens are billed differently and would be under-counted.
6. **Prices in `config/prices.toml`:** the mock models have fake prices. DeepSeek was verified on its official page; Haiku, Sonnet and Gemini Flash-Lite came from third-party pages and carry a `HUMAN CHECK` comment until compared with the official pages.
7. **The config and price tables are loaded once at start-up.** There is no hot reload.
