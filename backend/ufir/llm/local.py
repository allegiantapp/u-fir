"""Self-hosted model behind an OpenAI-compatible endpoint (Ollama today, vLLM in the pilot).

This is the on-premises path: case data never leaves government servers.
"""

from __future__ import annotations

import json
from typing import Any, Callable

import httpx

from ufir.config import Settings
from ufir.llm import cache
from ufir.llm.base import LLMProvider, LLMUnavailable, T, Tier, ToolCall, ToolRunResult, ToolSpec


class LocalProvider(LLMProvider):
    name = "local"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.base = settings.local_base_url.rstrip("/")

    def model_for(self, tier: Tier) -> str:
        return self.settings.local_model

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            r = httpx.post(f"{self.base}/chat/completions", json=payload, timeout=300)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMUnavailable(f"Local model endpoint {self.base} unavailable: {e}") from e
        return r.json()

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
        model = self.model_for(tier)
        key = cache.cache_key(
            kind="structured", provider="local", model=model, system=system, prompt=prompt,
            schema=schema.model_json_schema(),
        )
        hit = cache.get(key)
        if hit is not None:
            return schema.model_validate(hit)
        data = self._post(
            {
                "model": model,
                "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
                },
            }
        )
        content = data["choices"][0]["message"].get("content") or ""
        try:
            parsed = schema.model_validate_json(content)
        except Exception:
            return None
        cache.put(key, parsed.model_dump(mode="json"))
        return parsed

    def text(
        self,
        *,
        tier: Tier,
        system: str,
        prompt: str,
        effort: str | None = None,
        max_tokens: int = 8000,
    ) -> str:
        model = self.model_for(tier)
        key = cache.cache_key(kind="text", provider="local", model=model, system=system, prompt=prompt)
        hit = cache.get(key)
        if hit is not None:
            return hit
        data = self._post(
            {
                "model": model,
                "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            }
        )
        out = data["choices"][0]["message"].get("content") or ""
        cache.put(key, out)
        return out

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
        model = self.model_for(tier)
        tool_defs = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}}
            for t in tools
        ]
        convo: list[dict[str, Any]] = [{"role": "system", "content": system}, *messages]
        calls: list[ToolCall] = []
        msg: dict[str, Any] = {}
        for _ in range(max_turns):
            data = self._post({"model": model, "messages": convo, "tools": tool_defs})
            msg = data["choices"][0]["message"]
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                break
            convo.append(msg)
            for tc in tool_calls:
                fn = tc["function"]
                args = fn.get("arguments") or "{}"
                args = json.loads(args) if isinstance(args, str) else args
                try:
                    out, err = execute(fn["name"], args), False
                except Exception as e:
                    out, err = f"Error: {e}", True
                calls.append(ToolCall(fn["name"], args, out, err))
                convo.append({"role": "tool", "tool_call_id": tc.get("id", fn["name"]), "content": out})
        return ToolRunResult(text=msg.get("content") or "", tool_calls=calls, model=model)
