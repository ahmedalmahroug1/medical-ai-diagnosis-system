"""
app/llm/openai_gateway.py
-------------------------
The OpenAI-backed implementation of LLMGateway.

This is the ONLY file in the system that imports `openai`. Everything else
depends on the LLMGateway interface, so replacing the provider means adding a
sibling implementation here — no agent changes.

What this single choke point centralises (the reason agents must not call OpenAI
directly, as they did in V2):
    - model selection via ModelTier → concrete model name,
    - timeout and a retry loop (retries handled here, in one place, and logged),
    - uniform error wrapping into LLMError,
    - token-usage logging for cost visibility.

Note on retries: only the non-streaming calls retry. A failed stream cannot be
retried cleanly because partial output may already have been yielded to the
caller, so streaming makes a single attempt and surfaces failure as LLMError.

Note on prompt caching: OpenAI caches long, repeated prompt prefixes
automatically for supported models, so a large static system prompt benefits
without any special handling here.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Sequence

from openai import AsyncOpenAI, OpenAIError

from app.config import settings
from app.llm.base import LLMError, LLMGateway, LLMMessage, ModelTier

logger = logging.getLogger(__name__)


class OpenAIGateway(LLMGateway):
    """LLMGateway backed by the OpenAI Chat Completions API."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        default_tier: ModelTier = ModelTier.REASONING,
        timeout: float | None = None,
        max_retries: int | None = None,
        temperature: float | None = None,
        backoff_s: float = 0.5,
    ) -> None:
        key = api_key if api_key is not None else settings.OPENAI_API_KEY
        if not key:
            raise ValueError(
                "OPENAI_API_KEY is not set. Pass api_key=... or set the env var."
            )

        self._timeout = settings.LLM_TIMEOUT_S if timeout is None else timeout
        self._max_retries = settings.LLM_MAX_RETRIES if max_retries is None else max_retries
        self._temperature = settings.LLM_TEMPERATURE if temperature is None else temperature
        self._backoff = backoff_s
        self._default_tier = default_tier
        self._model_for: dict[ModelTier, str] = {
            ModelTier.FAST: settings.MODEL_FAST,
            ModelTier.REASONING: settings.MODEL_REASONING,
        }

        # max_retries=0: we run (and log) retries ourselves so all retry policy
        # lives in one place rather than being split with the SDK's own retries.
        self._client = AsyncOpenAI(api_key=key, max_retries=0, timeout=self._timeout)

    def model_name_for(self, tier: ModelTier) -> str:
        """The concrete model name a tier maps to (useful for logging/tests)."""
        return self._model_for[tier]

    # ── Public API ───────────────────────────────────────────────────────────

    async def complete_structured(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> dict[str, Any]:
        content = await self._complete(
            self._build(system, user, history), model, json_mode=True
        )
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise LLMError(f"LLM returned invalid JSON: {exc}") from exc

    async def complete_text(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> str:
        return await self._complete(
            self._build(system, user, history), model, json_mode=False
        )

    async def stream_text(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> AsyncIterator[str]:
        model_name = self._resolve(model)
        messages = self._build(system, user, history)
        try:
            stream = await self._client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=self._temperature,
                stream=True,
                stream_options={"include_usage": True},
            )
            async for chunk in stream:
                choices = chunk.choices
                if choices and choices[0].delta and choices[0].delta.content:
                    yield choices[0].delta.content
                # The final chunk carries usage when include_usage is set.
                if getattr(chunk, "usage", None):
                    self._log_usage(model_name, chunk.usage, attempt=1)
        except OpenAIError as exc:
            raise LLMError(f"LLM streaming failed: {exc}") from exc

    # ── Internals ────────────────────────────────────────────────────────────

    def _resolve(self, tier: ModelTier | None) -> str:
        return self._model_for[tier or self._default_tier]

    def _build(
        self,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None,
    ) -> list[dict[str, str]]:
        """Assemble the message list: system prompt, prior turns, current user."""
        messages: list[dict[str, str]] = [{"role": "system", "content": system}]
        if history:
            messages.extend({"role": m.role, "content": m.content} for m in history)
        messages.append({"role": "user", "content": user})
        return messages

    async def _complete(
        self,
        messages: list[dict[str, str]],
        tier: ModelTier | None,
        *,
        json_mode: bool,
    ) -> str:
        """Non-streaming call with a logged retry loop. Returns the text content."""
        model_name = self._resolve(tier)
        attempts = self._max_retries + 1
        last_exc: Exception | None = None

        for attempt in range(1, attempts + 1):
            try:
                kwargs: dict[str, Any] = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": self._temperature,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}

                resp = await self._client.chat.completions.create(**kwargs)
                self._log_usage(model_name, getattr(resp, "usage", None), attempt)
                return resp.choices[0].message.content or ""
            except OpenAIError as exc:
                last_exc = exc
                logger.warning(
                    "LLM attempt %d/%d failed (model=%s): %s",
                    attempt, attempts, model_name, exc,
                )
                if attempt < attempts:
                    await asyncio.sleep(self._backoff * attempt)  # linear backoff

        raise LLMError(
            f"LLM call failed after {attempts} attempt(s): {last_exc}"
        ) from last_exc

    def _log_usage(self, model_name: str, usage: Any, attempt: int) -> None:
        if usage is not None:
            logger.info(
                "LLM ok model=%s attempt=%d prompt=%s completion=%s total=%s",
                model_name, attempt,
                getattr(usage, "prompt_tokens", "?"),
                getattr(usage, "completion_tokens", "?"),
                getattr(usage, "total_tokens", "?"),
            )
