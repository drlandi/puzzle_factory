from decimal import Decimal

import pytest

from factory.budget import BudgetGuard, RunLimits, estimate_tokens
from factory.errors import BudgetExceededError, RunLimitExceededError


def guard() -> BudgetGuard:
    return BudgetGuard(Decimal(15), Decimal(20))


def test_below_warning_is_fine() -> None:
    guard().check_before_call(Decimal(1), Decimal("0.01"))
    assert not guard().is_warning(Decimal("14.99"))


def test_warning_starts_at_warn_amount() -> None:
    assert guard().is_warning(Decimal(15))
    assert guard().is_warning(Decimal("19.99"))


def test_hard_stop_refuses_at_stop_amount() -> None:
    with pytest.raises(BudgetExceededError, match="hard stop reached"):
        guard().check_before_call(Decimal(20), Decimal(0))


def test_hard_stop_refuses_above_stop_amount() -> None:
    with pytest.raises(BudgetExceededError):
        guard().check_before_call(Decimal(25), Decimal(0))


def test_worst_case_of_next_call_is_included() -> None:
    with pytest.raises(BudgetExceededError, match="worst case"):
        guard().check_before_call(Decimal("19.99"), Decimal("0.05"))


def test_call_that_lands_exactly_on_stop_is_allowed() -> None:
    guard().check_before_call(Decimal("19.99"), Decimal("0.01"))


def test_warn_must_be_below_stop() -> None:
    with pytest.raises(ValueError):
        BudgetGuard(Decimal(20), Decimal(20))


def test_estimate_over_estimates() -> None:
    assert estimate_tokens("") == 1
    assert estimate_tokens("x" * 300) == 101


def test_run_limits_refuse_when_cap_would_be_passed() -> None:
    run = RunLimits(max_tokens=100)
    run.check(100)
    run.add(60)
    run.check(40)
    with pytest.raises(RunLimitExceededError):
        run.check(41)
