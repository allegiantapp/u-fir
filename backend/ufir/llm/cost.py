"""Local cost estimation and usage logging. Estimation makes no API calls."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from ufir.config import get_settings

# USD per million tokens (input, output), Anthropic first-party rates as of 2026-10.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
BATCH_DISCOUNT = 0.5


def estimate_tokens(text: str) -> int:
    """Rough token count. Non-Latin scripts (Telugu) tokenise much less efficiently."""
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    other = len(text) - ascii_chars
    return int(ascii_chars / 3.6 + other / 1.2) + 1


@dataclass
class CostEstimate:
    model: str
    calls: int
    input_tokens: int
    output_tokens: int
    batch: bool

    @property
    def usd(self) -> float:
        pin, pout = PRICES.get(self.model, (4.00, 20.00))
        cost = (self.input_tokens * pin + self.output_tokens * pout) / 1_000_000
        return cost * (BATCH_DISCOUNT if self.batch else 1.0)

    def describe(self) -> str:
        mode = "batch (50% off)" if self.batch else "standard"
        return (
            f"{self.calls} calls to {self.model} [{mode}]: "
            f"~{self.input_tokens:,} input + ~{self.output_tokens:,} output tokens "
            f"(incl. thinking) ≈ ${self.usd:,.2f}"
        )


def estimate(
    model: str, prompts: list[str], output_tokens_per_call: int, batch: bool = False
) -> CostEstimate:
    return CostEstimate(
        model=model,
        calls=len(prompts),
        input_tokens=sum(estimate_tokens(p) for p in prompts),
        output_tokens=output_tokens_per_call * len(prompts),
        batch=batch,
    )


def spent_usd() -> float:
    """What the logged Claude calls have cost so far, at the list prices above.

    Cache reads are billed at 0.1x the input price and cache writes at 1.25x (5-minute cache)."""
    path = get_settings().cache_dir / "usage.jsonl"
    if not path.exists():
        return 0.0
    total = 0.0
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        pin, pout = PRICES.get(r.get("model", ""), (4.00, 20.00))
        usd = (r.get("input_tokens", 0) * pin + r.get("output_tokens", 0) * pout
               + r.get("cache_read_input_tokens", 0) * pin * 0.1
               + r.get("cache_creation_input_tokens", 0) * pin * 1.25) / 1_000_000
        total += usd * (BATCH_DISCOUNT if r.get("kind") == "batch" else 1.0)
    return round(total, 4)


def log_usage(model: str, kind: str, usage: object | None) -> None:
    """Append real token usage from an API response to data/cache/usage.jsonl."""
    if usage is None:
        return
    s = get_settings()
    s.cache_dir.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": time.time(),
        "model": model,
        "kind": kind,
        "input_tokens": getattr(usage, "input_tokens", 0) or 0,
        "output_tokens": getattr(usage, "output_tokens", 0) or 0,
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
    }
    with open(s.cache_dir / "usage.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
