from pathlib import Path

import pytest

from factory.config import load_config
from factory.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]


def make_config(
    builder_family: str = "a",
    reviewer_family: str = "b",
    warn: str = "15",
    stop: str = "20",
    role_provider: str = "mock",
    extra_providers: str = "",
) -> str:
    return f"""
[budget]
warn_usd = "{warn}"
stop_usd = "{stop}"
max_tokens_per_run = 1000

[providers.mock]
kind = "mock"
{extra_providers}

[roles.builder]
provider = "{role_provider}"
model = "m1"
family = "{builder_family}"
max_output_tokens = 100

[roles.reviewer]
provider = "mock"
model = "m2"
family = "{reviewer_family}"
max_output_tokens = 100
"""


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "roles.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_default_config_loads() -> None:
    config = load_config(ROOT / "config" / "roles.toml")
    assert set(config.roles) >= {"builder", "reviewer", "planner", "escalation"}
    assert config.budget.warn_usd < config.budget.stop_usd


def test_valid_config(tmp_path: Path) -> None:
    config = load_config(write(tmp_path, make_config()))
    assert config.roles["builder"].model == "m1"
    assert str(config.budget.stop_usd) == "20"


def test_same_family_for_builder_and_reviewer_is_rejected(tmp_path: Path) -> None:
    path = write(tmp_path, make_config(builder_family="x", reviewer_family="x"))
    with pytest.raises(ConfigError, match="different model family"):
        load_config(path)


def test_warn_must_be_below_stop(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="lower than"):
        load_config(write(tmp_path, make_config(warn="20", stop="20")))


def test_unknown_provider_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not defined"):
        load_config(write(tmp_path, make_config(role_provider="nope")))


def test_real_provider_requires_key_env(tmp_path: Path) -> None:
    extra = '\n[providers.real]\nkind = "anthropic"\n'
    with pytest.raises(ConfigError, match="api_key_env"):
        load_config(write(tmp_path, make_config(extra_providers=extra)))


def test_openai_compat_requires_base_url(tmp_path: Path) -> None:
    extra = '\n[providers.ds]\nkind = "openai_compat"\napi_key_env = "K"\n'
    with pytest.raises(ConfigError, match="base_url"):
        load_config(write(tmp_path, make_config(extra_providers=extra)))


def test_unknown_kind_is_rejected(tmp_path: Path) -> None:
    extra = '\n[providers.odd]\nkind = "carrier_pigeon"\n'
    with pytest.raises(ConfigError, match="kind"):
        load_config(write(tmp_path, make_config(extra_providers=extra)))


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "missing.toml")


def test_invalid_toml(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(write(tmp_path, "this is = = not toml"))
