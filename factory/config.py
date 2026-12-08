"""Loading and validating the role/provider/budget configuration (TOML)."""

import tomllib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .errors import ConfigError

PROVIDER_KINDS = frozenset({"mock", "anthropic", "gemini", "openai_compat"})


@dataclass(frozen=True)
class ProviderSpec:
    """How to reach one provider. API keys are read from an environment variable."""

    kind: str
    api_key_env: str | None
    base_url: str | None
    disable_thinking: bool = False
    timeout_seconds: float | None = None  # None: the provider default (120 s)


@dataclass(frozen=True)
class ModelSpec:
    """The model assigned to one role."""

    provider: str
    model: str
    family: str
    max_output_tokens: int


@dataclass(frozen=True)
class BudgetSpec:
    """Monthly warning and hard-stop amounts, and the per-run token cap."""

    warn_usd: Decimal
    stop_usd: Decimal
    max_tokens_per_run: int


@dataclass(frozen=True)
class FactoryConfig:
    """Everything the router needs to know, validated."""

    roles: dict[str, ModelSpec]
    providers: dict[str, ProviderSpec]
    budget: BudgetSpec


def read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file, turning I/O and syntax problems into ConfigError."""
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError as error:
        raise ConfigError(f"config file not found: {path}") from error
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"invalid TOML in {path}: {error}") from error


def require(table: dict[str, Any], key: str, where: str) -> Any:
    """Return table[key] or raise a ConfigError that says where it is missing."""
    if key not in table:
        raise ConfigError(f"missing '{key}' in {where}")
    return table[key]


def parse_decimal(value: Any, where: str) -> Decimal:
    """Parse a non-negative finite decimal from a string or number."""
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ConfigError(f"{where} is not a number: {value!r}") from error
    if not number.is_finite() or number < 0:
        raise ConfigError(f"{where} must be a non-negative number, got {value!r}")
    return number


def parse_positive_int(value: Any, where: str) -> int:
    """Parse a strictly positive integer."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigError(f"{where} must be a positive integer, got {value!r}")
    return value


def _table(data: dict[str, Any], key: str, where: str) -> dict[str, Any]:
    value = require(data, key, where)
    if not isinstance(value, dict):
        raise ConfigError(f"'{key}' in {where} must be a table")
    return value


def _parse_provider(name: str, table: dict[str, Any]) -> ProviderSpec:
    where = f"providers.{name}"
    kind = require(table, "kind", where)
    if kind not in PROVIDER_KINDS:
        raise ConfigError(f"{where}.kind must be one of {sorted(PROVIDER_KINDS)}, got {kind!r}")
    api_key_env = table.get("api_key_env")
    base_url = table.get("base_url")
    if kind != "mock" and not api_key_env:
        raise ConfigError(f"{where} needs 'api_key_env' (the environment variable with the key)")
    if kind == "openai_compat" and not base_url:
        raise ConfigError(f"{where} needs 'base_url' for kind 'openai_compat'")
    disable_thinking = table.get("disable_thinking", False)
    if not isinstance(disable_thinking, bool):
        raise ConfigError(f"{where}.disable_thinking must be true or false")
    timeout = table.get("timeout_seconds")
    if timeout is not None and (
        isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0
    ):
        raise ConfigError(f"{where}.timeout_seconds must be a positive number")
    return ProviderSpec(
        kind=kind,
        api_key_env=api_key_env,
        base_url=base_url,
        disable_thinking=disable_thinking,
        timeout_seconds=float(timeout) if timeout is not None else None,
    )


def _parse_role(name: str, table: dict[str, Any], providers: dict[str, ProviderSpec]) -> ModelSpec:
    where = f"roles.{name}"
    provider = str(require(table, "provider", where))
    if provider not in providers:
        raise ConfigError(f"{where}.provider '{provider}' is not defined under [providers]")
    return ModelSpec(
        provider=provider,
        model=str(require(table, "model", where)),
        family=str(require(table, "family", where)),
        max_output_tokens=parse_positive_int(
            require(table, "max_output_tokens", where), f"{where}.max_output_tokens"
        ),
    )


def load_config(path: Path) -> FactoryConfig:
    """Load and validate the roles/providers/budget file."""
    data = read_toml(path)

    budget_table = _table(data, "budget", str(path))
    budget = BudgetSpec(
        warn_usd=parse_decimal(require(budget_table, "warn_usd", "budget"), "budget.warn_usd"),
        stop_usd=parse_decimal(require(budget_table, "stop_usd", "budget"), "budget.stop_usd"),
        max_tokens_per_run=parse_positive_int(
            require(budget_table, "max_tokens_per_run", "budget"), "budget.max_tokens_per_run"
        ),
    )
    if budget.warn_usd >= budget.stop_usd:
        raise ConfigError("budget.warn_usd must be lower than budget.stop_usd")

    providers = {
        name: _parse_provider(name, table)
        for name, table in _table(data, "providers", str(path)).items()
    }

    roles = {
        name: _parse_role(name, table, providers)
        for name, table in _table(data, "roles", str(path)).items()
    }
    if not roles:
        raise ConfigError("at least one role must be configured")

    builder = roles.get("builder")
    reviewer = roles.get("reviewer")
    if builder is not None and reviewer is not None and builder.family == reviewer.family:
        raise ConfigError(
            "reviewer must come from a different model family than builder "
            f"(both are '{builder.family}')"
        )

    return FactoryConfig(roles=roles, providers=providers, budget=budget)
