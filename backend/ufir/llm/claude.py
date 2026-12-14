"""Claude provider (Anthropic API). Every network call is gated by the spending guard."""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from pydantic import BaseModel

from ufir.config import Settings
from ufir.llm import cache
from ufir.llm.base import (
    BatchItem,
    LLMProvider,
    PaidCallNotApproved,
    T,
    Tier,
    ToolCall,
    ToolRunResult,
    ToolSpec,
)
from ufir.llm.cost import log_usage, spent_usd

FALLBACK_BETA = "server-side-fallback-2026-07-01"
REFUSED = {"__refused__": True}


def require_paid_approval() -> None:
    """Checked before every call. Settings are re-read each time, so a revoked approval or a lowered
    limit takes effect at once."""
    s = Settings()
    if not s.paid_api_approved:
        raise PaidCallNotApproved(
            "Paid Claude API call blocked: set UFIR_PAID_API_APPROVED=true in .env only after "
            "the project owner has approved this specific run."
        )
    spent = spent_usd()
    if spent >= s.spend_limit_usd:
        raise PaidCallNotApproved(
            f"The spending limit of ${s.spend_limit_usd:.2f} has been reached (${spent:.2f} used). "
            "Raise UFIR_SPEND_LIMIT_USD in .env only with the owner's approval."
        )


def _schema_for(schema: type[BaseModel]) -> dict[str, Any]:
    try:
        from anthropic.lib._parse._transform import transform_schema

        return transform_schema(schema.model_json_schema())
    except Exception:  # private helper moved; fall back to the plain Pydantic schema
        return schema.model_json_schema()


class ClaudeProvider(LLMProvider):
    name = "claude"

    def __init__(self, settings: Settings):
        self.settings = settings
        self._client_obj = None

    def model_for(self, tier: Tier) -> str:
        if tier == "chat":
            return self.settings.model_chat
        return self.settings.model_reasoning if tier == "reasoning" else self.settings.model_bulk

    def _default_effort(self, tier: Tier) -> str:
        return "medium" if tier == "reasoning" else "low"

    def _client(self):
        require_paid_approval()
        if self._client_obj is None:
            import anthropic

            key = Settings().anthropic_api_key
            self._client_obj = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        return self._client_obj

    @staticmethod
    def _system(system: str) -> list[dict[str, Any]]:
        return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]

    def structured(
        self,
        *,
        tier: Tier,
        system: str,
        prompt: str,
        schema: type[T],
        effort: str | None = None,
        max_tokens: int = 16000,
    ) -> T | None:
        model = self.model_for(tier)
        effort = effort or self._default_effort(tier)
        key = cache.cache_key(
            kind="structured", model=model, system=system, prompt=prompt,
            schema=schema.model_json_schema(), effort=effort,
        )
        hit = cache.get(key)
        if hit is not None:
            return None if hit == REFUSED else schema.model_validate(hit)

        client = self._client()
        common = dict(
            model=model,
            max_tokens=max_tokens,
            system=self._system(system),
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            output_config={"effort": effort},
        )
        if tier == "reasoning":
            # Server-side refusal fallback is available for the Opus tier, not for Haiku.
            resp = client.beta.messages.parse(**common, betas=[FALLBACK_BETA], fallbacks="default")
        else:
            resp = client.messages.parse(**common)
        log_usage(model, "structured", resp.usage)

        if resp.stop_reason in ("refusal", "max_tokens") or resp.parsed_output is None:
            cache.put(key, REFUSED)
            return None
        cache.put(key, resp.parsed_output.model_dump(mode="json"))
        return resp.parsed_output

    def text(
        self,
        *,
        tier: Tier,
        system: str,
        prompt: str,
        effort: str | None = None,
        max_tokens: int = 16000,
    ) -> str:
        model = self.model_for(tier)
        effort = effort or self._default_effort(tier)
        key = cache.cache_key(kind="text", model=model, system=system, prompt=prompt, effort=effort)
        hit = cache.get(key)
        if hit is not None:
            return hit

        client = self._client()
        common = dict(
            model=model,
            max_tokens=max_tokens,
            system=self._system(system),
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": effort},
        )
        if tier == "reasoning":
            resp = client.beta.messages.create(**common, betas=[FALLBACK_BETA], fallbacks="default")
        else:
            resp = client.messages.create(**common)
        log_usage(model, "text", resp.usage)
        if resp.stop_reason == "refusal":
            return ""
        out = "".join(b.text for b in resp.content if b.type == "text")
        cache.put(key, out)
        return out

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
        """The reasoning model reads one page picture. The same picture with the same instructions is answered
        from the cache, so reading a test picture twice costs nothing the second time."""
        import base64
        import hashlib

        model = self.model_for("reasoning")
        effort = effort or self._default_effort("reasoning")
        key = cache.cache_key(
            kind="image", model=model, system=system, prompt=prompt, image=hashlib.sha256(image).hexdigest(),
            media_type=media_type, schema=schema.model_json_schema(), effort=effort,
        )
        hit = cache.get(key)
        if hit is not None:
            return None if hit == REFUSED else schema.model_validate(hit)

        client = self._client()
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                         "data": base64.standard_b64encode(image).decode("ascii")}},
            {"type": "text", "text": prompt},
        ]
        resp = client.beta.messages.parse(
            model=model, max_tokens=max_tokens, system=self._system(system),
            messages=[{"role": "user", "content": content}], output_format=schema,
            output_config={"effort": effort}, betas=[FALLBACK_BETA], fallbacks="default",
        )
        log_usage(model, "image", resp.usage)
        if resp.stop_reason == "refusal":
            cache.put(key, REFUSED)
            return None
        if resp.parsed_output is None:  # cut off: not kept, so a second try asks again
            return None
        cache.put(key, resp.parsed_output.model_dump(mode="json"))
        return resp.parsed_output

    def structured_batch(
        self, *, tier: Tier, items: list[BatchItem], schema: type[T], effort: str | None = None
    ) -> dict[str, T | None]:
        """Message Batches API: half price, asynchronous. Cached items are not resent."""
        from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
        from anthropic.types.messages.batch_create_params import Request

        model = self.model_for(tier)
        effort = effort or self._default_effort(tier)
        json_schema = _schema_for(schema)
        results: dict[str, T | None] = {}
        pending: dict[str, tuple[BatchItem, str]] = {}

        for i, it in enumerate(items):
            key = cache.cache_key(
                kind="structured", model=model, system=it.system, prompt=it.prompt,
                schema=schema.model_json_schema(), effort=effort,
            )
            hit = cache.get(key)
            if hit is not None:
                results[it.custom_id] = None if hit == REFUSED else schema.model_validate(hit)
            else:
                pending[f"r{i}"] = (it, key)  # batch custom_ids must be short and plain
        if not pending:
            return results

        client = self._client()
        batch = client.messages.batches.create(
            requests=[
                Request(
                    custom_id=cid,
                    params=MessageCreateParamsNonStreaming(
                        model=model,
                        max_tokens=16000,
                        system=self._system(it.system),
                        messages=[{"role": "user", "content": it.prompt}],
                        output_config={
                            "effort": effort,
                            "format": {"type": "json_schema", "schema": json_schema},
                        },
                    ),
                )
                for cid, (it, _) in pending.items()
            ]
        )
        while True:
            b = client.messages.batches.retrieve(batch.id)
            if b.processing_status == "ended":
                break
            time.sleep(30)

        for r in client.messages.batches.results(batch.id):
            it, key = pending[r.custom_id]
            if r.result.type != "succeeded":
                results[it.custom_id] = None
                continue
            msg = r.result.message
            log_usage(model, "batch", msg.usage)
            text = next((blk.text for blk in msg.content if blk.type == "text"), "")
            try:
                parsed = schema.model_validate_json(text)
            except Exception:
                cache.put(key, REFUSED)
                results[it.custom_id] = None
                continue
            cache.put(key, parsed.model_dump(mode="json"))
            results[it.custom_id] = parsed
        return results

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
        client = self._client()
        # Strict mode only for tools whose every property is required: the API caps strict schemas at 20 tools,
        # 24 optional and 16 union-typed parameters in all. The other tools rely on the model's own adherence,
        # and their inputs are checked by the code that runs them.
        def strict(schema: dict[str, Any]) -> bool:
            return set(schema.get("required", [])) == set(schema.get("properties", {}))

        tool_defs = [
            {"name": t.name, "description": t.description, "input_schema": t.input_schema,
             **({"strict": True} if strict(t.input_schema) else {})}
            for t in tools
        ]
        convo = list(messages)
        calls: list[ToolCall] = []
        resp = None
        for _ in range(max_turns):
            require_paid_approval()  # the limit is checked before every call of the loop
            resp = client.beta.messages.create(
                model=model,
                max_tokens=16000,
                system=self._system(system),
                tools=tool_defs,
                messages=convo,
                output_config={"effort": self._default_effort(tier)},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
            log_usage(model, "tools", resp.usage)
            if resp.stop_reason != "tool_use":
                break
            # Append the full content unchanged (keeps thinking blocks valid), then all results
            # together in one user message.
            convo.append({"role": "assistant", "content": resp.content})
            results = []
            for blk in resp.content:
                if blk.type != "tool_use":
                    continue
                tool_input = blk.input if isinstance(blk.input, dict) else json.loads(blk.input)
                try:
                    out, err = execute(blk.name, tool_input), False
                except Exception as e:  # report tool errors back to the model
                    out, err = f"Error: {e}", True
                calls.append(ToolCall(blk.name, tool_input, out, err))
                results.append(
                    {"type": "tool_result", "tool_use_id": blk.id, "content": out, "is_error": err}
                )
            convo.append({"role": "user", "content": results})

        text = ""
        if resp is not None and resp.stop_reason != "refusal":
            text = "".join(b.text for b in resp.content if b.type == "text")
        return ToolRunResult(text=text, tool_calls=calls, model=model)
