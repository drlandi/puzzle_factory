# ruff: noqa: F811
"""The builder falls back to a second model only when the first stays unavailable."""

from dataclasses import replace
from pathlib import Path

import pytest

from factory.builder import FALLBACK_ROLE, parse_issue, report, run_build
from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.errors import ProviderError
from factory.providers import ProviderResponse
from factory.router import Router, build_router

from .test_builder import GOOD, ISSUE, ROOT, ScriptedProvider, repo  # noqa: F401


class Down:
    """A provider that always fails with the given error text (and counts the calls)."""

    def __init__(self, message: str) -> None:
        self.message = message
        self.calls = 0

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.calls += 1
        raise ProviderError(self.message)


def make_router(tmp_path: Path, main: object, fallback: object | None) -> Router:
    config = load_config(ROOT / "config" / "roles_mock.toml")
    roles = dict(config.roles)
    providers = {"mock": main}
    if fallback is not None:
        roles[FALLBACK_ROLE] = replace(roles["builder"], provider="mock_fb", model="mock-mid")
        providers["mock_fb"] = fallback
    config = replace(config, roles=roles)
    prices = load_prices(ROOT / "config" / "prices.toml")
    return Router(config, prices, CostLog(tmp_path / "costs.csv"), providers)  # type: ignore[arg-type]


def test_temporary_error_uses_fallback_and_says_so(tmp_path: Path, repo: Path) -> None:
    down = Down("HTTP 503 high demand")
    router = make_router(tmp_path, down, ScriptedProvider(GOOD))
    spec = parse_issue(ISSUE)
    result = run_build(router, spec, repo, ref="#1")
    assert result.passed
    assert down.calls == 1
    assert result.attempts[0].model == "mock-mid"
    text = report(spec, result, router.model_of("builder"))
    assert "FALLBACK" in text and "`mock-mid`" in text
    assert "| attempt | model |" in text
    log = (tmp_path / "costs.csv").read_text(encoding="utf-8")
    assert "builder_fallback" in log and "mock-mid" in log


@pytest.mark.parametrize("message", ["HTTP 400 bad request", "HTTP 401 bad key", "timed out"])
def test_real_mistakes_and_timeouts_are_not_rerouted(
    tmp_path: Path,
    repo: Path,
    message: str,
) -> None:
    fallback = ScriptedProvider(GOOD)
    router = make_router(tmp_path, Down(message), fallback)
    with pytest.raises(ProviderError):
        run_build(router, parse_issue(ISSUE), repo, ref="#1")
    assert fallback.prompts == []


def test_without_fallback_role_the_error_stays(tmp_path: Path, repo: Path) -> None:
    router = make_router(tmp_path, Down("HTTP 503 high demand"), None)
    with pytest.raises(ProviderError):
        run_build(router, parse_issue(ISSUE), repo, ref="#1")


def test_normal_run_report_has_no_fallback_text(tmp_path: Path, repo: Path) -> None:
    fallback = ScriptedProvider(GOOD)
    router = make_router(tmp_path, ScriptedProvider(GOOD), fallback)
    spec = parse_issue(ISSUE)
    result = run_build(router, spec, repo, ref="#1")
    text = report(spec, result, router.model_of("builder"))
    assert "FALLBACK" not in text and fallback.prompts == []


def test_build_router_skips_fallback_whose_key_is_missing(tmp_path: Path) -> None:
    router = build_router(
        ROOT / "config" / "roles.toml",
        ROOT / "config" / "prices.toml",
        tmp_path / "c.csv",
        environ={"DEEPSEEK_API_KEY": "x"},
        only_role="builder",
        optional_roles=(FALLBACK_ROLE,),
    )
    assert not router.has_role(FALLBACK_ROLE)


def test_build_router_keeps_fallback_when_both_keys_exist(tmp_path: Path) -> None:
    router = build_router(
        ROOT / "config" / "roles.toml",
        ROOT / "config" / "prices.toml",
        tmp_path / "c.csv",
        environ={"GEMINI_API_KEY": "x", "DEEPSEEK_API_KEY": "y"},
        only_role="builder",
        optional_roles=(FALLBACK_ROLE,),
    )
    assert router.has_role(FALLBACK_ROLE)
