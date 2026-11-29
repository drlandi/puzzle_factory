"""Exceptions raised by the model router. All of them inherit from FactoryError."""


class FactoryError(Exception):
    """Base class for every router error."""


class ConfigError(FactoryError):
    """The role, provider, price or budget configuration is invalid."""


class UnknownRoleError(FactoryError):
    """A role was requested that is not configured."""


class UnknownPriceError(FactoryError):
    """A model has no price entry, so its cost cannot be computed."""


class BudgetExceededError(FactoryError):
    """A call was refused because it would pass the monthly hard stop."""


class RunLimitExceededError(FactoryError):
    """A call was refused because it would pass the per-run token cap."""


class ProviderError(FactoryError):
    """A provider call failed or returned an unusable response."""
