"""Provider-neutral LLM interface.

The chat service depends only on this module. A provider turns a system prompt plus a
list of turns into a stream of ``TextDelta`` items followed by exactly one ``Completion``.
Failures are raised as ``ProviderError`` with a stable machine code, so the API and UI
never have to understand vendor-specific exception types.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, Protocol, Union


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class Completion:
    model: str
    stop_reason: str | None
    input_tokens: int = 0
    output_tokens: int = 0
    served_by_fallback: bool = False


StreamItem = Union[TextDelta, Completion]


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class LLMProvider(Protocol):
    name: str
    model: str
    #: False for stubs. The UI shows a warning badge whenever this is False.
    is_language_model: bool
    note: str

    def stream(self, system: str, turns: list[ChatTurn]) -> AsyncIterator[StreamItem]: ...
