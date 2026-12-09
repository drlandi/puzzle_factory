"""Checks on the committed config files that point at real providers."""

from decimal import Decimal
from pathlib import Path

import pytest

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


def test_every_role_in_smoke_and_m0_configs_has_a_price_and_a_known_provider() -> None:
    prices = load_prices(ROOT / "config" / "prices.toml")
    for name in ("smoke.toml", "m0.toml"):
        config = load_config(ROOT / "config" / name)
        for role_name, role in config.roles.items():
            prices.price(role.model)  # raises if the model has no price
            assert role.provider in config.providers, (name, role_name)


def test_candidate_roles_exist_with_expected_models() -> None:
    m0 = load_config(ROOT / "config" / "m0.toml")
    assert m0.roles["builder_deepseek"].model == "deepseek-flash"
    assert m0.roles["builder_haiku"].model == "claude-haiku-5-5"
    assert m0.roles["builder_gemini_lite"].model == "gemini-3.1-flash-lite"
    families = {role.family for role in m0.roles.values()}
    assert families == {"deepseek", "anthropic", "google"}
    smoke = load_config(ROOT / "config" / "smoke.toml")
    assert {"smoke", "smoke_anthropic", "smoke_gemini"} <= set(smoke.roles)


def test_a_run_needs_only_the_key_of_its_own_provider(tmp_path: Path) -> None:
    from factory.errors import ProviderError, UnknownRoleError
    from factory.router import build_router

    config, prices, log = ROOT / "config" / "m0.toml", ROOT / "config" / "prices.toml", tmp_path / "c.csv"
    router = build_router(config, prices, log, environ={"ANTHROPIC_API_KEY": "x"}, only_role="builder_haiku")
    assert router.model_of("builder_haiku") == "claude-haiku-5-5"
    with pytest.raises(ProviderError):  # the key of ITS provider is missing
        build_router(config, prices, log, environ={"DEEPSEEK_API_KEY": "x"}, only_role="builder_haiku")
    with pytest.raises(UnknownRoleError):
        build_router(config, prices, log, environ={}, only_role="builder_nope")
    with pytest.raises(UnknownRoleError):  # other roles are not available on a one-role router
        router.model_of("builder_deepseek")


def test_deepseek_big_cap_role_exists_and_fits_the_run_cap() -> None:
    m0 = load_config(ROOT / "config" / "m0.toml")
    big = m0.roles["builder_deepseek_32k"]
    assert big.model == m0.roles["builder_deepseek"].model
    assert big.max_output_tokens == 32000
    assert m0.budget.max_tokens_per_run >= 3 * big.max_output_tokens


def test_real_roles_are_the_m0_choices_and_priced() -> None:
    config = load_config(ROOT / "config" / "roles.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    assert config.roles["builder"].model == "deepseek-flash"
    assert config.roles["builder_fallback"].model == "gemini-3.1-flash-lite"
    assert config.roles["reviewer"].model == "claude-haiku-5-5"
    assert config.roles["escalation"].model == "claude-sonnet-5-5"
    assert config.roles["builder"].family != config.roles["reviewer"].family
    for role in config.roles.values():
        prices.price(role.model)
        assert role.provider in config.providers
    assert set(config.providers) == {"gemini", "anthropic", "anthropic_planner", "deepseek"}
    assert config.roles["second_reviewer"].model == "deepseek-flash"
    assert config.roles["second_reviewer"].family not in {"google", "anthropic"}


def test_real_config_needs_all_keys_and_builds_with_them() -> None:
    from factory.providers import build_providers

    config = load_config(ROOT / "config" / "roles.toml")
    with pytest.raises(Exception, match="API_KEY"):
        build_providers(config, environ={})
    built = build_providers(
        config, environ={"GEMINI_API_KEY": "x", "ANTHROPIC_API_KEY": "y", "DEEPSEEK_API_KEY": "z"}
    )
    assert set(built) == {"gemini", "anthropic", "anthropic_planner", "deepseek"}


def test_builder_needs_only_its_own_key_and_reviewer_only_its_own(tmp_path: Path) -> None:
    from factory.router import build_router

    config, prices, log = ROOT / "config" / "roles.toml", ROOT / "config" / "prices.toml", tmp_path / "c.csv"
    builder_keys = {"DEEPSEEK_API_KEY": "x"}
    reviewer_keys = {"ANTHROPIC_API_KEY": "y"}
    assert build_router(config, prices, log, environ=builder_keys, only_role="builder").model_of(
        "builder"
    )
    assert build_router(config, prices, log, environ=reviewer_keys, only_role="reviewer").model_of(
        "reviewer"
    )
