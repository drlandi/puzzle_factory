"""Budget guard (monthly warning and hard stop) and per-run token limits."""

from dataclasses import dataclass
from decimal import Decimal

from .errors import BudgetExceededError, RunLimitExceededError


def estimate_tokens(text: str) -> int:
    """Deliberately over-estimates (about 3 characters per token) so limits err on the safe side."""
    return len(text) // 3 + 1


@dataclass
class RunLimits:
    """Token cap for one workflow run. One instance per run."""

    max_tokens: int
    used: int = 0

    def check(self, estimated_tokens: int) -> None:
        """Refuse a call that could push this run past its cap."""
        if self.used + estimated_tokens > self.max_tokens:
            raise RunLimitExceededError(
                f"run token cap {self.max_tokens} would be exceeded "
                f"(used {self.used}, this call may use up to {estimated_tokens})"
            )

    def add(self, tokens: int) -> None:
        self.used += tokens


class BudgetGuard:
    """Warn at `warn`, refuse at `stop`. Refusal also uses the worst case of the next call."""

    def __init__(self, warn: Decimal, stop: Decimal) -> None:
        if warn >= stop:
            raise ValueError("warn must be lower than stop")
        self.warn = warn
        self.stop = stop

    def check_before_call(self, month_total: Decimal, worst_case_cost: Decimal) -> None:
        """Raise BudgetExceededError if the stop is reached, or the next call could pass it."""
        if month_total >= self.stop:
            raise BudgetExceededError(
                f"monthly hard stop reached: spent ${month_total} of ${self.stop}"
            )
        if month_total + worst_case_cost > self.stop:
            raise BudgetExceededError(
                f"call refused: spent ${month_total}, worst case for this call "
                f"${worst_case_cost}, hard stop ${self.stop}"
            )

    def is_warning(self, month_total: Decimal) -> bool:
        return month_total >= self.warn
