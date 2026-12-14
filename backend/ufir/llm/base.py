"""Provider-neutral interface for the language-model features of u-FIR.

Pipeline code talks only to `LLMProvider`. Swapping Claude for a self-hosted model,
or for no model at all, is a configuration change (`UFIR_LLM_PROVIDER`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, TypeVar

from pydantic import BaseModel

# "bulk" = high-volume, simpler work (extraction, synthetic text). "reasoning" = judgement-heavy
# work (section reasoning, summaries, drafts, reading handwriting). "chat" = the Assistant, where an
# officer is waiting for the reply: a faster model, at low effort, for look-up questions.
Tier = Literal["bulk", "reasoning", "chat"]

T = TypeVar("T", bound=BaseModel)


class LLMUnavailable(RuntimeError):
    """Raised when a feature needs a model but the active provider can't supply one."""


class PaidCallNotApproved(LLMUnavailable):
    """Raised when a paid API call is attempted without the owner's explicit approval."""


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass
class ToolCall:
    name: str
    input: dict[str, Any]
    output: str
    is_error: bool = False


@dataclass
class ToolRunResult:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""


@dataclass
class BatchItem:
    custom_id: str
    system: str
    prompt: str


class LLMProvider(ABC):
    name: str = "base"
    is_offline: bool = False

    def model_for(self, tier: Tier) -> str:
        return ""

    @abstractmethod
    def structured(
        self,
        *,
        tier: Tier,
        system: str,
        prompt: str,
        schema: type[T],
        effort: str | None = None,
        max_tokens: int = 8000,
    ) -> T | None:
        """Return a validated instance of `schema`, or None if the model declined."""

    @abstractmethod
    def text(
        self,
        *,
        tier: Tier,
        system: str,
        prompt: str,
        effort: str | None = None,
        max_tokens: int = 8000,
    ) -> str: ...

    def read_image(
        self,
        *,
        system: str,
        prompt: str,
        image: bytes,
        media_type: str,
        schema: type[T],
        effort: str | None = None,
        max_tokens: int = 12000,
    ) -> T | None:
        """Read one picture (a scanned or photographed page) into `schema`. Only a model that sees pictures can."""
        raise LLMUnavailable(f"The '{self.name}' model setting cannot read pictures")

    def structured_batch(
        self, *, tier: Tier, items: list[BatchItem], schema: type[T], effort: str | None = None
    ) -> dict[str, T | None]:
        """Default: run items one by one. Providers with a cheaper batch path override this."""
        return {
            it.custom_id: self.structured(
                tier=tier, system=it.system, prompt=it.prompt, schema=schema, effort=effort
            )
            for it in items
        }

    def run_tools(
        self,
        *,
        tier: Tier,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        execute: Callable[[str, dict[str, Any]], str],
        max_turns: int = 8,
    ) -> ToolRunResult:
        raise LLMUnavailable(f"Provider '{self.name}' does not support tool use")
