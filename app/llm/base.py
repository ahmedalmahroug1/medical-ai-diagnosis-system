"""
app/llm/base.py
---------------
The provider-agnostic LLM interface that every agent depends on.

Why an interface (not just a concrete OpenAI class):
    1. Swappability — the concrete provider can change (a different model, a
       different vendor, or a local model on the Pi) by adding one implementation,
       without touching any agent. Agents depend on this abstraction, not on
       OpenAI.
    2. Testability — paths and agents can be tested offline and deterministically
       against a FakeGateway, with no network, no API key, and no cost. This alone
       justifies the interface: without it, testing the diagnostic path would
       require real OpenAI calls.

This module is intentionally dependency-free (standard library only). It defines
WHAT a gateway does; the OpenAI specifics live in openai_gateway.py.

The interface offers three primitives; paths compose them as needed:
    - complete_structured → one JSON object (for agents that return structured
      data, e.g. the differential + next-question reasoner).
    - complete_text       → one plain-text answer (e.g. report prose).
    - stream_text         → text streamed chunk-by-chunk (for the patient-facing
      reply, later surfaced over SSE so words appear as they are generated).

It deliberately does NOT know about domain models (Hypothesis, VisitState, …).
It returns plain dicts/strings; callers validate those into their own models.
That keeps the gateway pure infrastructure with zero coupling to the clinical
layer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, AsyncIterator, Literal, Sequence


class ModelTier(str, Enum):
    """
    Which class of model to use for a call. The gateway maps each tier to a
    concrete model name (in settings), so an agent expresses intent ("this is
    cheap turn-taking" vs "this is hard reasoning") instead of hard-coding a
    model string. Swapping the underlying model is then a config change.
    """
    FAST = "fast"            # cheap/low-latency: conversational turns, extraction
    REASONING = "reasoning"  # most capable: diagnosis, evidence synthesis


@dataclass(frozen=True)
class LLMMessage:
    """
    One prior conversational turn passed as history. Immutable.

    A small gateway-level type kept separate from the domain `Message` on purpose:
    the gateway is infrastructure and must not couple to the clinical model. The
    diagnostic path adapts its transcript into these when it needs history.
    """
    role: Literal["user", "assistant"]
    content: str


class LLMError(RuntimeError):
    """
    Any failure while talking to the LLM (timeout, transport, bad output),
    wrapping the provider's own exception types so callers catch one error and
    stay decoupled from the underlying SDK.
    """


class LLMGateway(ABC):
    """The single interface every agent uses to talk to a language model."""

    @abstractmethod
    async def complete_structured(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> dict[str, Any]:
        """Return a single parsed JSON object. Raises LLMError on failure or
        if the model does not return valid JSON."""
        ...

    @abstractmethod
    async def complete_text(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> str:
        """Return a single plain-text completion. Raises LLMError on failure."""
        ...

    @abstractmethod
    def stream_text(
        self,
        *,
        system: str,
        user: str,
        history: Sequence[LLMMessage] | None = None,
        model: ModelTier | None = None,
    ) -> AsyncIterator[str]:
        """
        Stream a completion as text chunks. Implemented as an async generator,
        so callers do `async for chunk in gateway.stream_text(...)`.
        Raises LLMError if the stream cannot be started or fails.
        """
        ...
