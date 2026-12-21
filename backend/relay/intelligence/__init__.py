from typing import Protocol

from pydantic import BaseModel


class IntentProvider(Protocol):
    """Accept only locally redacted text. No execution authority."""

    async def interpret(self, redacted_text: str, schema: type[BaseModel]) -> BaseModel: ...
