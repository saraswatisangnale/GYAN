"""Deterministic offline provider.

This is *not* a language model and says so in every reply. It exists so the full
stack (streaming, persistence, cancel, edit, regenerate) can be developed, tested and
demonstrated without network access or API spend. It is selected only by explicit
configuration (``AETHER_LLM_PROVIDER=offline-echo``); it is never a silent fallback.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator

from .base import ChatTurn, Completion, StreamItem, TextDelta


class OfflineEchoProvider:
    name = "offline-echo"
    model = "offline-echo"
    is_language_model = False
    note = "Deterministic local stub for development. It does not generate answers."

    def __init__(self, delay_s: float = 0.02):
        self.delay_s = delay_s

    @staticmethod
    def render(turns: list[ChatTurn]) -> str:
        last_user = next((t for t in reversed(turns) if t.role == "user"), None)
        text = last_user.content if last_user else ""
        quoted = "\n".join("> " + line for line in text[:500].splitlines()) or "> (empty)"
        n_user = sum(1 for t in turns if t.role == "user")
        return (
            "**Offline echo — this is not an AI response.**\n\n"
            f"AETHER received your message ({len(text)} characters; user turn {n_user} "
            "in the history sent to the provider) and stored it:\n\n"
            f"{quoted}\n\n"
            "To get model answers, set `AETHER_LLM_PROVIDER=anthropic` and provide "
            "Anthropic credentials."
        )

    async def stream(self, system: str, turns: list[ChatTurn]) -> AsyncIterator[StreamItem]:
        reply = self.render(turns)
        # Split on whitespace but keep it, so the concatenated deltas equal `reply` exactly.
        for piece in re.findall(r"\S+\s*|\s+", reply):
            if self.delay_s:
                await asyncio.sleep(self.delay_s)
            yield TextDelta(piece)
        yield Completion(model=self.model, stop_reason="end_turn")
