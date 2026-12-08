from pathlib import Path
from typing import Any

import pytest

from factory.config import load_config
from factory.errors import ProviderError
from factory.providers import (
    AnthropicProvider,
    GeminiProvider,
    MockProvider,
    OpenAICompatProvider,
    build_providers,
    with_retries,
)

ROOT = Path(__file__).resolve().parents[2]


class FakeHttp:
    """Records the request and returns a canned JSON response."""

    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.url = ""
        self.headers: dict[str, str] = {}
        self.body: dict[str, Any] = {}

    def __call__(
        self, url: str, headers: dict[str, str], body: dict[str, Any], timeout: float
    ) -> dict[str, Any]:
        self.url, self.headers, self.body = url, headers, body
        return self.response


def test_anthropic_request_and_response() -> None:
    http = FakeHttp(
        {
            "content": [{"type": "text", "text": "hel"}, {"type": "text", "text": "lo"}],
            "usage": {"input_tokens": 11, "output_tokens": 7},
        }
    )
    result = AnthropicProvider("KEY", http).complete("claude-x", "be brief", "hi", 256)
    assert http.url == "https://api.anthropic.com/v1/messages"
    assert http.headers["x-api-key"] == "KEY"
    assert http.headers["anthropic-version"] == "2023-06-01"
    assert http.body == {
        "model": "claude-x",
        "max_tokens": 256,
        "system": "be brief",
        "messages": [{"role": "user", "content": "hi"}],
    }
    assert (result.text, result.input_tokens, result.output_tokens) == ("hello", 11, 7)


def test_anthropic_without_system_prompt() -> None:
    http = FakeHttp({"content": [], "usage": {"input_tokens": 1, "output_tokens": 0}})
    AnthropicProvider("KEY", http).complete("m", None, "hi", 10)
    assert "system" not in http.body


def test_gemini_counts_thinking_tokens_as_output() -> None:
    http = FakeHttp(
        {
            "candidates": [{"content": {"parts": [{"text": "answer"}]}}],
            "usageMetadata": {
                "promptTokenCount": 20,
                "candidatesTokenCount": 5,
                "thoughtsTokenCount": 40,
            },
        }
    )
    result = GeminiProvider("KEY", http).complete("gemini-x", "sys", "hi", 128)
    assert http.url == (
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-x:generateContent"
    )
    assert http.headers["x-goog-api-key"] == "KEY"
    assert http.body["generationConfig"] == {"maxOutputTokens": 128}
    assert http.body["systemInstruction"] == {"parts": [{"text": "sys"}]}
    assert (result.text, result.input_tokens, result.output_tokens) == ("answer", 20, 45)


def test_openai_compatible_request_and_response() -> None:
    http = FakeHttp(
        {
            "choices": [{"message": {"content": "done"}}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 3},
        }
    )
    provider = OpenAICompatProvider("KEY", "https://api.example.com/v1/", http)
    result = provider.complete("m", "sys", "hi", 64)
    assert http.url == "https://api.example.com/v1/chat/completions"
    assert http.headers["authorization"] == "Bearer KEY"
    assert http.body["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hi"},
    ]
    assert http.body["max_tokens"] == 64
    assert (result.text, result.input_tokens, result.output_tokens) == ("done", 9, 3)


def test_openai_compatible_can_disable_thinking() -> None:
    reply = {
        "choices": [{"message": {"content": "ok"}}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1},
    }
    off = FakeHttp(reply)
    OpenAICompatProvider("K", "https://x", off, disable_thinking=True).complete("m", None, "hi", 8)
    assert off.body["thinking"] == {"type": "disabled"}
    default = FakeHttp(reply)
    OpenAICompatProvider("K", "https://x", default).complete("m", None, "hi", 8)
    assert "thinking" not in default.body


@pytest.mark.parametrize(
    "provider",
    [
        AnthropicProvider("K", FakeHttp({"oops": 1})),
        GeminiProvider("K", FakeHttp({"oops": 1})),
        OpenAICompatProvider("K", "https://x", FakeHttp({"oops": 1})),
    ],
)
def test_unexpected_response_shape_is_a_provider_error(provider: Any) -> None:
    with pytest.raises(ProviderError, match="unexpected response shape"):
        provider.complete("m", None, "hi", 10)


def test_mock_provider_respects_max_output_tokens() -> None:
    result = MockProvider("ok", output_tokens=500).complete("m", None, "hi", 100)
    assert result.output_tokens == 100


def test_build_providers_for_default_config_needs_no_keys() -> None:
    config = load_config(ROOT / "config" / "roles_mock.toml")
    assert set(build_providers(config, environ={})) == {"mock"}


def test_build_providers_reports_missing_key(tmp_path: Path) -> None:
    path = tmp_path / "roles.toml"
    path.write_text(
        """
[budget]
warn_usd = "1"
stop_usd = "2"
max_tokens_per_run = 10

[providers.claude]
kind = "anthropic"
api_key_env = "MY_KEY"

[roles.builder]
provider = "claude"
model = "m"
family = "a"
max_output_tokens = 10
"""
    )
    config = load_config(path)
    with pytest.raises(ProviderError, match="MY_KEY"):
        build_providers(config, environ={})
    assert "claude" in build_providers(config, environ={"MY_KEY": "secret"})


def test_build_providers_passes_the_configured_timeout(tmp_path: Path) -> None:
    path = tmp_path / "roles.toml"
    path.write_text(
        """
[budget]
warn_usd = "1"
stop_usd = "2"
max_tokens_per_run = 10

[providers.claude]
kind = "anthropic"
api_key_env = "MY_KEY"
timeout_seconds = 450

[roles.builder]
provider = "claude"
model = "m"
family = "a"
max_output_tokens = 10
"""
    )
    built = build_providers(load_config(path), environ={"MY_KEY": "secret"})
    assert getattr(built["claude"], "_timeout") == 450.0  # noqa: B009


def test_anthropic_can_disable_thinking() -> None:
    reply = {
        "content": [{"type": "text", "text": "ok"}],
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    off = FakeHttp(reply)
    AnthropicProvider("K", off, disable_thinking=True).complete("m", None, "hi", 8)
    assert off.body["thinking"] == {"type": "between_tools"}
    default = FakeHttp(reply)
    AnthropicProvider("K", default).complete("m", None, "hi", 8)
    assert "thinking" not in default.body


class Flaky:
    """Fails with the given errors in order, then answers."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        self.calls = 0

    def __call__(
        self, url: str, headers: dict[str, str], body: dict[str, Any], timeout: float
    ) -> dict[str, Any]:
        self.calls += 1
        if self.errors:
            raise ProviderError(self.errors.pop(0))
        return {"ok": True}


def test_retry_waits_and_then_succeeds_after_a_503() -> None:
    waits: list[float] = []
    flaky = Flaky(["HTTP 503 from https://x: high demand", "HTTP 429 from https://x: slow down"])
    post = with_retries(flaky, delays=(1.0, 2.0, 3.0), sleep=waits.append)
    assert post("https://x", {}, {}, 5.0) == {"ok": True}
    assert flaky.calls == 3 and waits == [1.0, 2.0]


def test_retry_gives_up_after_the_last_delay_and_raises() -> None:
    waits: list[float] = []
    flaky = Flaky(["HTTP 503 from https://x: a"] * 10)
    post = with_retries(flaky, delays=(1.0, 2.0), sleep=waits.append)
    with pytest.raises(ProviderError, match="HTTP 503"):
        post("https://x", {}, {}, 5.0)
    assert flaky.calls == 3 and waits == [1.0, 2.0]


@pytest.mark.parametrize(
    "message",
    [
        "HTTP 400 from https://x: credit balance is too low",
        "HTTP 401 from https://x: bad key",
        "request to https://x failed: timed out",
    ],
)
def test_real_mistakes_and_timeouts_are_not_retried(message: str) -> None:
    waits: list[float] = []
    flaky = Flaky([message, message])
    post = with_retries(flaky, delays=(1.0, 2.0), sleep=waits.append)
    with pytest.raises(ProviderError):
        post("https://x", {}, {}, 5.0)
    assert flaky.calls == 1 and waits == []
