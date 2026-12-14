"""Switchable language-model layer: offline (default), Claude, or a local self-hosted model."""

from __future__ import annotations

from ufir.config import get_settings
from ufir.llm.base import (
    BatchItem,
    LLMProvider,
    LLMUnavailable,
    PaidCallNotApproved,
    ToolSpec,
)


class OfflineProvider(LLMProvider):
    """No model. Features detect `is_offline` and use their rule-based or template path."""

    name = "offline"
    is_offline = True

    def structured(self, **kwargs):
        raise LLMUnavailable("No language model configured (UFIR_LLM_PROVIDER=offline)")

    def text(self, **kwargs):
        raise LLMUnavailable("No language model configured (UFIR_LLM_PROVIDER=offline)")


_provider: LLMProvider | None = None


def get_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        s = get_settings()
        if s.llm_provider == "claude":
            from ufir.llm.claude import ClaudeProvider

            _provider = ClaudeProvider(s)
        elif s.llm_provider == "local":
            from ufir.llm.local import LocalProvider

            _provider = LocalProvider(s)
        else:
            _provider = OfflineProvider()
    return _provider


def set_provider(provider: LLMProvider | None) -> None:
    """Override the active provider (tests, or a one-off approved run)."""
    global _provider
    _provider = provider


__all__ = [
    "BatchItem",
    "LLMProvider",
    "LLMUnavailable",
    "OfflineProvider",
    "PaidCallNotApproved",
    "ToolSpec",
    "get_provider",
    "set_provider",
]
