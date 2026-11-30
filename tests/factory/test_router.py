import logging
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from factory.config import load_config
from factory.costs import CSV_HEADER, CostLog, load_prices
from factory.errors import (
    BudgetExceededError,
    ConfigError,
    ProviderError,
    RunLimitExceededError,
    UnknownPriceError,
    UnknownRoleError,
)
from factory.providers import MockProvider, ProviderResponse
from factory.router import Router, build_router

ROOT = Path(__file__).resolve().parents[2]
PROMPT = "x" * 300  # estimated at 101 input tokens


def fixed_clock() -> datetime:
    return datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def roles_text(warn: str = "15", stop: str = "20", run_cap: int = 200000) -> str:
    return f"""
[budget]
warn_usd = "{warn}"
stop_usd = "{stop}"
max_tokens_per_run = {run_cap}

[providers.mock]
kind = "mock"

[roles.builder]
provider = "mock"
model = "mock-cheap"
family = "a"
max_output_tokens = 4096

[roles.reviewer]
provider = "mock"
model = "mock-mid"
family = "b"
max_output_tokens = 2048

[roles.planner]
provider = "mock"
model = "mock-strong"
family = "c"
max_output_tokens = 4096

[roles.unpriced]
provider = "mock"
model = "no-such-model"
family = "d"
max_output_tokens = 10
"""


class Setup:
    def __init__(self, tmp_path: Path, **kwargs: object) -> None:
        roles = tmp_path / "roles.toml"
        roles.write_text(roles_text(**kwargs), encoding="utf-8")  # type: ignore[arg-type]
        self.config = load_config(roles)
        self.prices = load_prices(ROOT / "config" / "prices.toml")
        self.log_path = tmp_path / "metrics" / "costs.csv"
        self.log = CostLog(self.log_path, clock=fixed_clock)
        self.provider = MockProvider("ok", output_tokens=50)
        self.router = Router(self.config, self.prices, self.log, {"mock": self.provider})


def test_call_returns_text_and_logs_cost(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    result = setup.router.call("builder", PROMPT, ref="#12")
    expected = setup.prices.cost("mock-cheap", 101, 50)
    assert result.text == "ok"
    assert result.model == "mock-cheap"
    assert (result.input_tokens, result.output_tokens) == (101, 50)
    assert result.cost_usd == expected
    assert result.month_total_usd == expected
    assert not result.budget_warning
    rows = setup.log_path.read_text().splitlines()
    assert rows[0] == ",".join(CSV_HEADER)
    assert rows[1] == f"2026-11-29T12:00:00+00:00,#12,builder,mock-cheap,101,50,{expected}"


def test_each_role_uses_its_own_model(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    setup.router.call("builder", "hi", ref="#1")
    setup.router.call("reviewer", "hi", ref="#1")
    setup.router.call("planner", "hi", ref="#1")
    assert [model for model, _ in setup.provider.calls] == ["mock-cheap", "mock-mid", "mock-strong"]


def test_costs_accumulate_across_calls(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    first = setup.router.call("builder", PROMPT, ref="#1")
    second = setup.router.call("builder", PROMPT, ref="#2")
    assert second.month_total_usd == first.cost_usd + second.cost_usd


def test_unknown_role(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    with pytest.raises(UnknownRoleError):
        setup.router.call("wizard", "hi", ref="#1")
    assert setup.provider.calls == []


def test_model_without_price_is_refused_before_any_call(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    with pytest.raises(UnknownPriceError):
        setup.router.call("unpriced", "hi", ref="#1")
    assert setup.provider.calls == []
    assert not setup.log_path.exists()


def test_hard_stop_refuses_and_never_calls_the_provider(tmp_path: Path) -> None:
    setup = Setup(tmp_path, warn="0.5", stop="1.00")
    setup.log_path.parent.mkdir(parents=True)
    setup.log_path.write_text(
        ",".join(CSV_HEADER) + "\n2026-11-10T10:00:00+00:00,#0,builder,m,1,1,1.00\n"
    )
    with pytest.raises(BudgetExceededError, match="hard stop reached"):
        setup.router.call("builder", "hi", ref="#1")
    assert setup.provider.calls == []


def test_worst_case_of_a_call_can_trigger_the_stop(tmp_path: Path) -> None:
    # planner worst case: 4096 output tokens at $10/M = $0.04096, above a $0.01 stop
    setup = Setup(tmp_path, warn="0.005", stop="0.01")
    with pytest.raises(BudgetExceededError, match="worst case"):
        setup.router.call("planner", "hi", ref="#1")
    assert setup.provider.calls == []


def test_last_month_spending_does_not_count(tmp_path: Path) -> None:
    setup = Setup(tmp_path, warn="0.5", stop="1.00")
    setup.log_path.parent.mkdir(parents=True)
    setup.log_path.write_text(
        ",".join(CSV_HEADER) + "\n2026-10-10T10:00:00+00:00,#0,builder,m,1,1,5.00\n"
    )
    result = setup.router.call("builder", "hi", ref="#1")
    assert result.text == "ok"


def test_warning_is_flagged_and_logged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    setup = Setup(tmp_path, warn="0.5", stop="100")
    setup.log_path.parent.mkdir(parents=True)
    setup.log_path.write_text(
        ",".join(CSV_HEADER) + "\n2026-11-10T10:00:00+00:00,#0,builder,m,1,1,0.60\n"
    )
    with caplog.at_level(logging.WARNING, logger="factory.router"):
        result = setup.router.call("builder", "hi", ref="#1")
    assert result.budget_warning
    assert "budget warning" in caplog.text


def test_run_token_cap_refuses_a_call(tmp_path: Path) -> None:
    # One builder call is estimated at 101 input + 4096 max output = 4197 tokens.
    setup = Setup(tmp_path, run_cap=4300)
    setup.router.call("builder", PROMPT, ref="#1")  # 0 + 4197 <= 4300: allowed; actual use 151
    with pytest.raises(RunLimitExceededError):
        setup.router.call("builder", PROMPT, ref="#2")  # 151 + 4197 > 4300: refused
    assert len(setup.provider.calls) == 1


def test_provider_failure_logs_nothing(tmp_path: Path) -> None:
    class Failing:
        def complete(
            self, model: str, system: str | None, prompt: str, max_output_tokens: int
        ) -> ProviderResponse:
            raise ProviderError("boom")

    setup = Setup(tmp_path)
    router = Router(setup.config, setup.prices, setup.log, {"mock": Failing()})
    with pytest.raises(ProviderError):
        router.call("builder", "hi", ref="#1")
    assert not setup.log_path.exists()


def test_missing_provider_instance(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    router = Router(setup.config, setup.prices, setup.log, {})
    with pytest.raises(ConfigError, match="no provider instance"):
        router.call("builder", "hi", ref="#1")


def test_build_router_from_default_files(tmp_path: Path) -> None:
    router = build_router(
        ROOT / "config" / "roles_mock.toml",
        ROOT / "config" / "prices.toml",
        tmp_path / "costs.csv",
        environ={},
    )
    result = router.call("reviewer", "hello", ref="#1")
    assert result.model == "mock-mid"
    assert result.cost_usd > Decimal(0)
