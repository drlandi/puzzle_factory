"""Provider adapters: turn 'send this prompt' into each provider's HTTP API.

The Anthropic, Gemini and OpenAI-compatible (DeepSeek, Qwen) adapters follow each provider's
documented request/response format but have NOT yet been exercised against the live APIs.
They are unit-tested with an injected fake HTTP function. The first real call happens in the
M0 benchmark, where any mismatch will show up as a ProviderError.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from .budget import estimate_tokens
from .config import FactoryConfig, ProviderSpec
from .errors import ConfigError, ProviderError

JsonDict = dict[str, Any]
HttpPost = Callable[[str, dict[str, str], JsonDict, float], JsonDict]

DEFAULT_TIMEOUT_SECONDS = 120.0


@dataclass(frozen=True)
class ProviderResponse:
    """Text plus the token counts the provider reports (these are what gets billed)."""

    text: str
    input_tokens: int
    output_tokens: int


class Provider(Protocol):
    """Anything that can complete a prompt."""

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse: ...


def urllib_post(url: str, headers: dict[str, str], body: JsonDict, timeout: float) -> JsonDict:
    """POST JSON and return the parsed JSON response, using only the standard library."""
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise ProviderError(f"HTTP {error.code} from {url}: {detail}") from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ProviderError(f"request to {url} failed: {error}") from error
    if not isinstance(payload, dict):
        raise ProviderError(f"unexpected non-object JSON from {url}")
    return payload


RETRY_CODES = frozenset({429, 500, 502, 503, 504, 529})  # "try again later" answers
RETRY_DELAYS = (10.0, 30.0, 60.0, 120.0)  # seconds to wait before each retry


def is_temporary(error: Exception) -> bool:
    """True for a "try again later" answer of the server (see RETRY_CODES); never for a timeout."""
    return any(str(error).startswith(f"HTTP {code} ") for code in RETRY_CODES)


def with_retries(
    post: HttpPost,
    delays: tuple[float, ...] = RETRY_DELAYS,
    sleep: Callable[[float], None] = time.sleep,
) -> HttpPost:
    """Retry `post` after a temporary server answer (for example a 503 "high demand").

    Only the codes in RETRY_CODES are retried. A 400, a timeout or any other error is raised at
    once: a timed-out call may already have been billed. A refused call costs nothing.
    """

    def retrying(url: str, headers: dict[str, str], body: JsonDict, timeout: float) -> JsonDict:
        for wait in delays:
            try:
                return post(url, headers, body, timeout)
            except ProviderError as error:
                if not is_temporary(error):
                    raise
                print(f"{str(error)[:60]}... retrying in {wait:.0f} s", file=sys.stderr, flush=True)
                sleep(wait)
        return post(url, headers, body, timeout)

    return retrying


class MockProvider:
    """Deterministic fake model for tests and for running the factory without spending money."""

    def __init__(self, reply: str = "mock reply", output_tokens: int | None = None) -> None:
        self.reply = reply
        self.output_tokens = output_tokens
        self.calls: list[tuple[str, str]] = []

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.calls.append((model, prompt))
        input_tokens = estimate_tokens((system or "") + prompt)
        wanted = (
            self.output_tokens if self.output_tokens is not None else estimate_tokens(self.reply)
        )
        return ProviderResponse(self.reply, input_tokens, min(wanted, max_output_tokens))


class AnthropicProvider:
    """Anthropic Messages API."""

    def __init__(
        self,
        api_key: str,
        http_post: HttpPost = urllib_post,
        base_url: str = "https://api.anthropic.com",
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        disable_thinking: bool = False,
    ) -> None:
        self._api_key = api_key
        self._post = http_post
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._disable_thinking = disable_thinking

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        body: JsonDict = {
            "model": model,
            "max_tokens": max_output_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            body["system"] = system
        if self._disable_thinking:
            # Claude Sonnet 5.5 rejects type 'disabled' (HTTP 400); 'between_tools' = no up-front thinking.
            body["thinking"] = {"type": "between_tools"}
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        data = self._post(f"{self._base_url}/v1/messages", headers, body, self._timeout)
        try:
            text = "".join(
                str(block.get("text", ""))
                for block in data["content"]
                if block.get("type") == "text"
            )
            usage = data["usage"]
            return ProviderResponse(text, int(usage["input_tokens"]), int(usage["output_tokens"]))
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            raise ProviderError("unexpected response shape from anthropic") from error


class GeminiProvider:
    """Google Gemini generateContent API. Thinking tokens are billed as output."""

    def __init__(
        self,
        api_key: str,
        http_post: HttpPost = urllib_post,
        base_url: str = "https://generativelanguage.googleapis.com",
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._api_key = api_key
        self._post = http_post
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        body: JsonDict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_output_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        headers = {"x-goog-api-key": self._api_key, "content-type": "application/json"}
        url = f"{self._base_url}/v1beta/models/{model}:generateContent"
        data = self._post(url, headers, body, self._timeout)
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(part.get("text", "")) for part in parts)
            usage = data["usageMetadata"]
            output = int(usage.get("candidatesTokenCount", 0)) + int(
                usage.get("thoughtsTokenCount", 0)
            )
            return ProviderResponse(text, int(usage["promptTokenCount"]), output)
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as error:
            raise ProviderError("unexpected response shape from gemini") from error


class OpenAICompatProvider:
    """OpenAI-style /chat/completions API (DeepSeek, Qwen via Alibaba Model Studio, others)."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        http_post: HttpPost = urllib_post,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        disable_thinking: bool = False,
    ) -> None:
        self._api_key = api_key
        self._post = http_post
        self._disable_thinking = disable_thinking
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        messages: list[JsonDict] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        body: JsonDict = {"model": model, "messages": messages, "max_tokens": max_output_tokens}
        if self._disable_thinking:
            body["thinking"] = {"type": "disabled"}  # DeepSeek: no hidden reasoning tokens
        headers = {
            "authorization": f"Bearer {self._api_key}",
            "content-type": "application/json",
        }
        data = self._post(f"{self._base_url}/chat/completions", headers, body, self._timeout)
        try:
            text = str(data["choices"][0]["message"]["content"] or "")
            usage = data["usage"]
            return ProviderResponse(
                text, int(usage["prompt_tokens"]), int(usage["completion_tokens"])
            )
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as error:
            raise ProviderError("unexpected response shape from openai-compatible API") from error


def _build_one(
    name: str, spec: ProviderSpec, env: Mapping[str, str], http_post: HttpPost
) -> Provider:
    if spec.kind == "mock":
        return MockProvider()
    key = env.get(spec.api_key_env or "")
    if not key:
        raise ProviderError(
            f"environment variable {spec.api_key_env} is not set (needed by provider '{name}')"
        )
    timeout = spec.timeout_seconds or DEFAULT_TIMEOUT_SECONDS
    if spec.kind == "anthropic":
        return AnthropicProvider(
            key,
            http_post,
            base_url=spec.base_url or "https://api.anthropic.com",
            timeout=timeout,
            disable_thinking=spec.disable_thinking,
        )
    if spec.kind == "gemini":
        return GeminiProvider(
            key,
            http_post,
            base_url=spec.base_url or "https://generativelanguage.googleapis.com",
            timeout=timeout,
        )
    if spec.kind == "openai_compat" and spec.base_url:
        return OpenAICompatProvider(
            key, spec.base_url, http_post, disable_thinking=spec.disable_thinking, timeout=timeout
        )
    raise ConfigError(f"cannot build provider '{name}' of kind '{spec.kind}'")


def build_providers(
    config: FactoryConfig,
    environ: Mapping[str, str] | None = None,
    http_post: HttpPost | None = None,
) -> dict[str, Provider]:
    """Build one adapter per provider that some role actually uses."""
    env = os.environ if environ is None else environ
    http_post = with_retries(urllib_post) if http_post is None else http_post
    used = sorted({spec.provider for spec in config.roles.values()})
    return {name: _build_one(name, config.providers[name], env, http_post) for name in used}
