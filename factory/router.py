"""The model router: one call() that picks the model for a role, enforces limits, logs cost."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

from .budget import BudgetGuard, RunLimits, estimate_tokens
from .config import FactoryConfig, load_config
from .costs import CostLog, PriceTable, load_prices
from .errors import ConfigError, ProviderError, UnknownRoleError
from .providers import Provider, build_providers, is_temporary

logger = logging.getLogger("factory.router")


@dataclass(frozen=True)
class Completion:
    """What a call returns: the text, what it cost, and where the month stands."""

    text: str
    role: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    month_total_usd: Decimal
    budget_warning: bool


class Router:
    """Create one Router per workflow run (it tracks that run's token usage)."""

    def __init__(
        self,
        config: FactoryConfig,
        prices: PriceTable,
        cost_log: CostLog,
        providers: Mapping[str, Provider],
    ) -> None:
        self._config = config
        self._prices = prices
        self._log = cost_log
        self._providers = providers
        self._guard = BudgetGuard(config.budget.warn_usd, config.budget.stop_usd)
        self._run = RunLimits(config.budget.max_tokens_per_run)

    def model_of(self, role: str) -> str:
        """The model id a role currently points to (for result tables)."""
        spec = self._config.roles.get(role)
        if spec is None:
            raise UnknownRoleError(f"role '{role}' is not configured")
        return spec.model

    def has_role(self, role: str) -> bool:
        return role in self._config.roles

    def call_with_fallback(
        self, role: str, fallback_role: str, prompt: str, *, ref: str, system: str | None = None
    ) -> Completion:
        """`call(role)`; if the provider stays unavailable after its retries (a temporary server
        error such as 503 "high demand"), `call(fallback_role)` instead. The returned Completion says
        which role and model answered. A real mistake (400, bad key) or a timeout is never rerouted:
        a timed-out call may already have been billed, and a mistake would repeat on the other model.
        """
        try:
            return self.call(role, prompt, ref=ref, system=system)
        except ProviderError as error:
            if not is_temporary(error) or not self.has_role(fallback_role):
                raise
            logger.warning(
                "role '%s' is unavailable (%s); using fallback role '%s'",
                role,
                str(error)[:80],
                fallback_role,
            )
            return self.call(fallback_role, prompt, ref=ref, system=system)

    def call(self, role: str, prompt: str, *, ref: str, system: str | None = None) -> Completion:
        """Run `prompt` on the model assigned to `role`. `ref` is the issue/PR for the cost log.

        Order of checks (nothing is sent to a provider unless every check passes):
        role exists -> provider exists -> model has a price -> monthly budget (including the
        worst case of this call) -> per-run token cap.
        A call that fails at the provider is not logged (we cannot know what was billed); the
        provider-side spending limit is the backstop for that case.
        """
        spec = self._config.roles.get(role)
        if spec is None:
            raise UnknownRoleError(f"role '{role}' is not configured")
        provider = self._providers.get(spec.provider)
        if provider is None:
            raise ConfigError(f"no provider instance for '{spec.provider}' (role '{role}')")
        self._prices.price(spec.model)  # fail early if the model has no price

        estimated_input = estimate_tokens((system or "") + prompt)
        worst_case = self._prices.cost(spec.model, estimated_input, spec.max_output_tokens)
        month_total = self._log.current_month_total()
        self._guard.check_before_call(month_total, worst_case)
        self._run.check(estimated_input + spec.max_output_tokens)

        response = provider.complete(spec.model, system, prompt, spec.max_output_tokens)

        cost = self._prices.cost(spec.model, response.input_tokens, response.output_tokens)
        self._log.append(
            ref=ref,
            role=role,
            model=spec.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost=cost,
        )
        self._run.add(response.input_tokens + response.output_tokens)

        new_total = month_total + cost
        warning = self._guard.is_warning(new_total)
        if warning:
            logger.warning(
                "budget warning: $%s spent this month (warning at $%s, hard stop at $%s)",
                new_total,
                self._guard.warn,
                self._guard.stop,
            )
        return Completion(
            text=response.text,
            role=role,
            model=spec.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=cost,
            month_total_usd=new_total,
            budget_warning=warning,
        )


def build_router(
    config_path: Path,
    prices_path: Path,
    log_path: Path,
    providers: Mapping[str, Provider] | None = None,
    environ: Mapping[str, str] | None = None,
    only_role: str | None = None,
    optional_roles: tuple[str, ...] = (),
) -> Router:
    """Load the files and assemble a Router. Pass `providers` in tests to avoid real keys.

    `only_role` keeps just that role, so only its provider is built and only its API key is
    needed (a run for one candidate must not require the keys of the other candidates).
    `optional_roles` (for example a fallback) are kept too when they exist and their provider can
    be built (its API key is present); otherwise they are left out and the run goes on without them.
    """
    config = load_config(config_path)
    full = config
    if only_role is not None:
        spec = config.roles.get(only_role)
        if spec is None:
            raise UnknownRoleError(f"role '{only_role}' is not configured")
        config = replace(config, roles={only_role: spec})
    prices = load_prices(prices_path)
    if providers is not None:
        extra = {r: full.roles[r] for r in optional_roles if r in full.roles}
        return Router(
            replace(config, roles={**config.roles, **extra}), prices, CostLog(log_path), providers
        )
    built = build_providers(config, environ)
    for name in optional_roles:
        spec_opt = full.roles.get(name)
        if spec_opt is None or only_role is None:
            continue
        try:
            built.update(build_providers(replace(full, roles={name: spec_opt}), environ))
        except (ConfigError, ProviderError) as error:
            logger.warning("optional role '%s' is not available: %s", name, error)
            continue
        config = replace(config, roles={**config.roles, name: spec_opt})
    return Router(config, prices, CostLog(log_path), built)
