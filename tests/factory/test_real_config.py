"""Checks on the committed config files that point at real providers."""

from decimal import Decimal
from pathlib import Path

from factory.config import load_config
from factory.costs import load_prices

ROOT = Path(__file__).resolve().parents[2]


def test_smoke_config_loads_and_every_model_has_a_price() -> None:
    config = load_config(ROOT / "config" / "smoke.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    assert config.providers["deepseek"].kind == "openai_compat"
    assert config.providers["deepseek"].api_key_env == "DEEPSEEK_API_KEY"
    for role in config.roles.values():
        prices.price(role.model)  # raises if a model has no price


def test_deepseek_flash_price_is_recorded_as_peak_cache_miss() -> None:
    prices = load_prices(ROOT / "config" / "prices.toml")
    # 1000 input + 500 output tokens at 0.30 / 1.20 USD per million
    assert prices.cost("deepseek-flash", 1000, 500) == Decimal("0.000900")


def test_smoke_worst_case_is_tiny() -> None:
    config = load_config(ROOT / "config" / "smoke.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    role = config.roles["smoke"]
    worst = prices.cost(role.model, 100, role.max_output_tokens)
    assert worst < Decimal("0.001")
